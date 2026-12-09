"""Grammar and academic writing quality assessment module (15% suggested weight)."""

from __future__ import annotations

import re

from services.review_engine.evidence.models import (
    DimensionAssessment,
    Finding,
    extract_snippet,
)

INFORMAL_PATTERN = re.compile(
    r"\b(don't|can't|won't|isn't|aren't|it's|we're|they're|a lot of|really good|very big|stuff|things|gonna|wanna)\b",
    re.IGNORECASE,
)
REPEATED_WORD_PATTERN = re.compile(r"\b([a-zA-Z]+)\s+\1\b", re.IGNORECASE)
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")


def assess(text: str) -> dict:
    """Return an evidence-backed assessment for grammar and academic writing quality."""
    cleaned = text.strip()
    if len(cleaned) < 40:
        return DimensionAssessment(
            dimension="grammar",
            score=20.0,
            summary="Insufficient text to evaluate academic writing quality reliably.",
            confidence=0.2,
            findings=[
                Finding(
                    dimension="grammar",
                    severity="high",
                    location="Full manuscript",
                    evidence=extract_snippet(cleaned, 0, 100),
                    recommendation="Provide complete manuscript text for accurate grammar evaluation.",
                    confidence=0.9,
                )
            ],
            weaknesses=["Manuscript text is too short for thorough language analysis."],
        ).model_dump()

    words = cleaned.split()
    sentences = [s.strip() for s in SENTENCE_SPLIT_PATTERN.split(cleaned) if len(s.strip()) > 3]
    avg_sentence_len = len(words) / max(len(sentences), 1)

    informal_matches = list(INFORMAL_PATTERN.finditer(cleaned))
    repeated_matches = list(REPEATED_WORD_PATTERN.finditer(cleaned))
    long_sentences = [s for s in sentences if len(s.split()) > 45]

    score = 88.0
    findings: list[Finding] = []
    strengths: list[str] = []
    weaknesses: list[str] = []

    if informal_matches:
        penalty = min(20.0, len(informal_matches) * 4.0)
        score -= penalty
        m = informal_matches[0]
        findings.append(
            Finding(
                dimension="grammar",
                severity="medium" if len(informal_matches) >= 3 else "low",
                location=f"Character offset {m.start()}",
                evidence=extract_snippet(cleaned, max(0, m.start() - 30), 140),
                recommendation="Replace contractions and informal phrasing (e.g. 'don't', 'a lot of') with formal academic equivalents.",
                confidence=0.85,
            )
        )
        weaknesses.append(f"Detected {len(informal_matches)} informal expressions or contractions.")
    else:
        strengths.append("Consistent formal academic register without contractions or colloquialisms.")

    if repeated_matches:
        score -= min(12.0, len(repeated_matches) * 4.0)
        m = repeated_matches[0]
        findings.append(
            Finding(
                dimension="grammar",
                severity="low",
                location=f"Character offset {m.start()}",
                evidence=extract_snippet(cleaned, max(0, m.start() - 25), 120),
                recommendation=f"Remove duplicated word '{m.group(1)}'.",
                confidence=0.95,
            )
        )
        weaknesses.append(f"Found {len(repeated_matches)} accidental repeated-word typo(s).")

    if long_sentences:
        score -= min(12.0, len(long_sentences) * 3.0)
        findings.append(
            Finding(
                dimension="grammar",
                severity="low",
                location="Sentence readability",
                evidence=extract_snippet(long_sentences[0], 0, 160),
                recommendation="Split overly long sentences (>45 words) into concise clauses for clarity.",
                confidence=0.78,
            )
        )
        weaknesses.append(f"{len(long_sentences)} sentence(s) exceed 45 words, reducing readability.")
    elif 12.0 <= avg_sentence_len <= 28.0:
        score += 5.0
        strengths.append(f"Balanced average sentence length ({avg_sentence_len:.1f} words/sentence).")

    if not findings:
        findings.append(
            Finding(
                dimension="grammar",
                severity="info",
                location="Full manuscript",
                evidence=extract_snippet(cleaned, 0, 150),
                recommendation="Maintain current academic writing clarity during final copyediting.",
                confidence=0.75,
            )
        )

    score = round(max(0.0, min(100.0, score)), 2)
    confidence = round(min(0.9, 0.55 + min(len(words), 1500) / 4000), 2)

    return DimensionAssessment(
        dimension="grammar",
        score=score,
        summary=f"Evaluated {len(words)} words across {len(sentences)} sentences (avg {avg_sentence_len:.1f} words/sentence).",
        confidence=confidence,
        findings=findings,
        strengths=strengths,
        weaknesses=weaknesses,
        metrics={
            "word_count": len(words),
            "sentence_count": len(sentences),
            "avg_sentence_length": round(avg_sentence_len, 2),
            "informal_count": len(informal_matches),
            "repeated_word_count": len(repeated_matches),
        },
    ).model_dump()
