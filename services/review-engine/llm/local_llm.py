"""Local LLM integration (Ollama & OpenAI-compatible servers like LM Studio / vLLM)."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

import httpx

logger = logging.getLogger("raly.local_llm")


def _ollama_candidates() -> list[str]:
    env_url = os.getenv("OLLAMA_BASE_URL")
    if env_url:
        return [env_url.rstrip("/")]
    return ["http://host.docker.internal:11434", "http://localhost:11434"]


def _openai_compat_candidates() -> list[str]:
    env_url = os.getenv("LOCAL_OPENAI_BASE_URL")
    if env_url:
        return [env_url.rstrip("/")]
    return ["http://host.docker.internal:1234/v1", "http://localhost:1234/v1"]


def list_available_local_models() -> list[dict[str, str]]:
    """Discover locally running Ollama and OpenAI-compatible (LM Studio/vLLM) models."""
    models: list[dict[str, str]] = [
        {
            "id": "heuristic:default",
            "provider": "heuristic",
            "model": "default",
            "label": "Offline Heuristic (No LLM)",
        }
    ]

    seen_ids: set[str] = {"heuristic:default"}

    for base_url in _ollama_candidates():
        try:
            resp = httpx.get(f"{base_url}/api/tags", timeout=1.2)
            if resp.status_code == 200:
                for item in resp.json().get("models") or []:
                    name = item.get("name")
                    if name:
                        mid = f"ollama:{name}"
                        if mid not in seen_ids:
                            seen_ids.add(mid)
                            models.append(
                                {
                                    "id": mid,
                                    "provider": "ollama",
                                    "model": name,
                                    "label": f"Ollama: {name}",
                                }
                            )
                break
        except httpx.HTTPError:
            continue

    for base_url in _openai_compat_candidates():
        try:
            resp = httpx.get(f"{base_url}/models", timeout=1.0)
            if resp.status_code == 200:
                for item in resp.json().get("data") or []:
                    name = item.get("id")
                    if name:
                        mid = f"openai_compatible:{name}"
                        if mid not in seen_ids:
                            seen_ids.add(mid)
                            models.append(
                                {
                                    "id": mid,
                                    "provider": "openai_compatible",
                                    "model": name,
                                    "label": f"Local OpenAI: {name}",
                                }
                            )
                break
        except httpx.HTTPError:
            continue

    return models


def _extract_json_block(raw: str) -> dict[str, Any] | None:
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: recover quoted array items per key even if a small 1.5B model misses a bracket
    recovered: dict[str, list[str]] = {}
    for key in ("strengths", "weaknesses", "recommendations"):
        m = re.search(
            rf'"{key}"\s*:\s*\[(.*?)(?:\]|(?:"(?:strengths|weaknesses|recommendations)"\s*:))',
            cleaned,
            re.DOTALL | re.IGNORECASE,
        )
        if m:
            items = re.findall(r'"((?:[^"\\]|\\.)+)"', m.group(1))
            if items:
                recovered[key] = [i.replace('\\"', '"').strip() for i in items if i.strip()]
    if recovered:
        return recovered

    # Fallback 2: parse plain bulleted sections (STRENGTHS: / WEAKNESSES: / RECOMMENDATIONS:)
    section_map: dict[str, list[str]] = {}
    current_key: str | None = None
    for line in cleaned.splitlines():
        low = line.strip().lower().rstrip(":")
        if low in {"strengths", "weaknesses", "recommendations"}:
            current_key = low
            section_map.setdefault(current_key, [])
            continue
        if current_key and re.match(r"^[-*•\d.]+\s+", line.strip()):
            item = re.sub(r"^[-*•\d.]+\s+", "", line.strip()).strip()
            if item:
                section_map[current_key].append(item)
    return section_map if any(section_map.values()) else None


def _build_insights_prompt(
    *,
    text: str,
    dimensions: dict[str, Any],
    overall_score: float,
    grade: str,
) -> str:
    dim_summary = "\n".join(
        f"- {k}: {v.get('score')}/100 ({v.get('band')})"
        for k, v in dimensions.items()
        if isinstance(v, dict)
    )
    if len(text) > 2400:
        excerpt = f"{text[:1500]}\n...\n{text[-900:]}"
    else:
        excerpt = text
    return (
        "You are an expert academic peer reviewer. Based ONLY on the manuscript excerpt and dimension scores below, "
        "produce specific, concrete, paper-tailored Strengths, Weaknesses, and Recommendations.\n\n"
        f"Overall Score: {overall_score}/100 ({grade})\n"
        f"Dimension Scores:\n{dim_summary}\n\n"
        f"Manuscript Excerpt:\n{excerpt}\n\n"
        "Respond strictly with valid JSON in this exact format:\n"
        '{"strengths": ["..."], "weaknesses": ["..."], "recommendations": ["..."]}\n'
        "Provide 3 concise, manuscript-specific bullet strings in each list."
    )


def generate_llm_insights(
    *,
    llm_model: str,
    text: str,
    dimensions: dict[str, Any],
    overall_score: float,
    grade: str,
) -> dict[str, list[str]] | None:
    """
    Generate paper-specific strengths, weaknesses, and recommendations via a local LLM.
    Returns None if llm_model is heuristic or unreachable.
    """
    if not llm_model or llm_model.startswith("heuristic:"):
        return None

    provider, _, model_name = llm_model.partition(":")
    if not model_name:
        return None

    prompt = _build_insights_prompt(
        text=text,
        dimensions=dimensions,
        overall_score=overall_score,
        grade=grade,
    )

    raw_response: str | None = None
    if provider == "ollama":
        for base_url in _ollama_candidates():
            try:
                resp = httpx.post(
                    f"{base_url}/api/generate",
                    json={
                        "model": model_name,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"temperature": 0.2, "num_predict": 1400},
                    },
                    timeout=120.0,
                )
                if resp.status_code == 200:
                    raw_response = resp.json().get("response")
                    break
            except httpx.HTTPError as exc:
                logger.warning("Ollama call failed at %s: %s", base_url, exc)
                continue

    elif provider == "openai_compatible":
        for base_url in _openai_compat_candidates():
            try:
                resp = httpx.post(
                    f"{base_url}/chat/completions",
                    json={
                        "model": model_name,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.2,
                    },
                    timeout=90.0,
                )
                if resp.status_code == 200:
                    choices = resp.json().get("choices") or []
                    if choices:
                        raw_response = (choices[0].get("message") or {}).get("content")
                    break
            except httpx.HTTPError as exc:
                logger.warning("Local OpenAI-compatible call failed at %s: %s", base_url, exc)
                continue

    if not raw_response:
        return None

    parsed = _extract_json_block(raw_response)
    if not parsed:
        return None

    def _clean_list(key: str) -> list[str]:
        val = parsed.get(key)
        if not isinstance(val, list):
            return []
        return [str(item).strip() for item in val if str(item).strip()][:6]

    strengths = _clean_list("strengths")
    weaknesses = _clean_list("weaknesses")
    recommendations = _clean_list("recommendations")
    if not (strengths or weaknesses or recommendations):
        return None
    return {
        "strengths": strengths,
        "weaknesses": weaknesses,
        "recommendations": recommendations,
    }
