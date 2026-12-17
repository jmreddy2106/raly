"""Validates manuscript structure and classifies document types (research paper, term paper, thesis, etc.)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

DEFAULT_DOCUMENT_TYPE = "research_paper"

RESEARCH_SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("abstract", re.compile(r"\babstract\b", re.IGNORECASE)),
    ("introduction", re.compile(r"\bintroduction\b", re.IGNORECASE)),
    (
        "related_work",
        re.compile(
            r"\b(related work|literature review|literature survey|literature|background|prior work)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "methodology",
        re.compile(
            r"\b(methodology|methods|materials and methods|proposed method|approach|architecture)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "results",
        re.compile(
            r"\b(results and discussions?|results|experiments|evaluation|experimental setup|findings)\b",
            re.IGNORECASE,
        ),
    ),
    ("conclusion", re.compile(r"\b(conclusion|conclusions|future work|summary)\b", re.IGNORECASE)),
    ("references", re.compile(r"\b(references|bibliography|works cited)\b", re.IGNORECASE)),
    (
        "citations",
        re.compile(r"(\[\s*\d+(?:\s*[-,]\s*\d+)*\s*\]|\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*(?:19|20)\d{2}[a-z]?\))"),
    ),
]

CORE_ACADEMIC_SIGNALS = {"abstract", "introduction", "related_work", "methodology", "results", "references"}

_THESIS_CUE_PATTERN = re.compile(
    r"\b(thesis|dissertation|chapter\s+(?:\d+|[ivx]+)|partial fulfillment|"
    r"degree of|supervisor|advisor|committee|acknowledgements|list of figures|list of tables)\b",
    re.IGNORECASE,
)
_TERM_PAPER_CUE_PATTERN = re.compile(
    r"\b(term paper|coursework|assignment|instructor|professor|syllabus|submitted to|essay)\b",
    re.IGNORECASE,
)
_SURVEY_CUE_PATTERN = re.compile(
    r"\b(systematic review|literature survey|scoping review|prisma|taxonomy|we survey|state[- ]of[- ]the[- ]art survey)\b",
    re.IGNORECASE,
)
_TECH_REPORT_CUE_PATTERN = re.compile(
    r"\b(technical report|white\s*paper|executive summary|system architecture|rfc|specification)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class DocumentTypeSpec:
    """Specification of an academic/technical manuscript type."""

    id: str
    label: str
    description: str
    expected_sections: tuple[str, ...]
    required_anchors: tuple[str, ...]


DOCUMENT_TYPE_SPECS: dict[str, DocumentTypeSpec] = {
    "research_paper": DocumentTypeSpec(
        id="research_paper",
        label="Research Paper",
        description="Original empirical/theoretical paper (Abstract, Introduction, Literature/Related Work, Methodology, Results & Discussions, References).",
        expected_sections=("abstract", "introduction", "related_work", "methodology", "results", "conclusion", "references"),
        required_anchors=("abstract", "introduction", "related_work", "methodology", "results", "references"),
    ),
    "term_paper": DocumentTypeSpec(
        id="term_paper",
        label="Term Paper / Course Essay",
        description="Academic course paper or analytical essay (Introduction, Literature/Background, Discussion, Conclusion, References).",
        expected_sections=("introduction", "related_work", "conclusion", "references"),
        required_anchors=("introduction", "related_work", "conclusion", "references", "citations"),
    ),
    "thesis": DocumentTypeSpec(
        id="thesis",
        label="Thesis / Dissertation",
        description="Multi-chapter degree manuscript (Abstract, Introduction, Literature Review, Methodology, Results & Discussions, Bibliography).",
        expected_sections=("abstract", "introduction", "related_work", "methodology", "results", "conclusion", "references"),
        required_anchors=("abstract", "introduction", "related_work", "methodology", "references"),
    ),
    "survey_review": DocumentTypeSpec(
        id="survey_review",
        label="Survey / Literature Review",
        description="Systematic review or literature survey synthesizing prior work, taxonomy, and open challenges.",
        expected_sections=("abstract", "introduction", "related_work", "conclusion", "references"),
        required_anchors=("abstract", "introduction", "related_work", "references"),
    ),
    "technical_report": DocumentTypeSpec(
        id="technical_report",
        label="Technical Report / Whitepaper",
        description="Engineering or institutional report detailing architecture, design, evaluation, and recommendations.",
        expected_sections=("abstract", "introduction", "methodology", "results", "conclusion"),
        required_anchors=("abstract", "introduction", "methodology", "results", "conclusion"),
    ),
}


def list_document_types() -> list[dict[str, Any]]:
    """Return all supported document types for UI dropdowns (Research Paper first as default)."""
    items: list[dict[str, Any]] = []
    for spec in DOCUMENT_TYPE_SPECS.values():
        items.append(
            {
                "id": spec.id,
                "label": spec.label,
                "description": spec.description,
                "expected_sections": list(spec.expected_sections),
                "is_default": spec.id == DEFAULT_DOCUMENT_TYPE,
            }
        )
    items.append(
        {
            "id": "auto",
            "label": "Auto-Detect Manuscript Type",
            "description": "Automatically infer whether the document is a Research Paper, Term Paper, Thesis, Survey, or Technical Report.",
            "expected_sections": [],
            "is_default": False,
        }
    )
    return items


def classify_document_type(
    text: str,
    *,
    requested_type: str = DEFAULT_DOCUMENT_TYPE,
) -> dict[str, Any]:
    """
    Classify whether a manuscript is a research paper, term paper, thesis,
    survey review, or technical report based on structural sections and genre cues.
    """
    cleaned = text.strip()
    req = (requested_type or DEFAULT_DOCUMENT_TYPE).strip().lower()
    if req != "auto" and req not in DOCUMENT_TYPE_SPECS:
        req = DEFAULT_DOCUMENT_TYPE

    detected_sections = [name for name, pat in RESEARCH_SECTION_PATTERNS if pat.search(cleaned)]
    section_set = set(detected_sections)
    word_count = len(cleaned.split())

    thesis_cues = sorted({m.group(0).lower() for m in _THESIS_CUE_PATTERN.finditer(cleaned)})
    term_cues = sorted({m.group(0).lower() for m in _TERM_PAPER_CUE_PATTERN.finditer(cleaned)})
    survey_cues = sorted({m.group(0).lower() for m in _SURVEY_CUE_PATTERN.finditer(cleaned)})
    tech_cues = sorted({m.group(0).lower() for m in _TECH_REPORT_CUE_PATTERN.finditer(cleaned)})

    scores: dict[str, float] = {
        "research_paper": 0.0,
        "term_paper": 0.0,
        "thesis": 0.0,
        "survey_review": 0.0,
        "technical_report": 0.0,
    }
    signals_map: dict[str, list[str]] = {k: [] for k in scores}

    # Research Paper scoring: classic IMRaD + Literature/Results
    imrad_core = [s for s in ("abstract", "introduction", "related_work", "methodology", "results") if s in section_set]
    scores["research_paper"] += len(imrad_core) * 1.4
    if "references" in section_set or "citations" in section_set:
        scores["research_paper"] += 1.0
    if {"abstract", "methodology", "results"} <= section_set:
        scores["research_paper"] += 1.8
        signals_map["research_paper"].append(
            "Contains core empirical sections (Abstract, Methodology, Results/Discussions)."
        )
    if "related_work" in section_set:
        signals_map["research_paper"].append("Includes Literature / Related Work positioning.")

    # Thesis / Dissertation scoring (theses also contain IMRaD sections, so strong thesis cues must outweigh baseline IMRaD)
    if thesis_cues:
        scores["thesis"] += 4.5 + min(5.5, len(thesis_cues) * 1.2)
        signals_map["thesis"].append(f"Thesis/dissertation markers detected: {', '.join(thesis_cues[:4])}.")
    if word_count >= 6000 and len(imrad_core) >= 4:
        scores["thesis"] += 2.5
        signals_map["thesis"].append(f"Extended manuscript length ({word_count} words) with multi-section depth.")

    # Term Paper scoring
    if term_cues:
        scores["term_paper"] += 4.0 + min(4.5, len(term_cues) * 1.1)
        signals_map["term_paper"].append(f"Course/term-paper markers detected: {', '.join(term_cues[:4])}.")
    if "introduction" in section_set and ("references" in section_set or "citations" in section_set) and "methodology" not in section_set and "abstract" not in section_set:
        scores["term_paper"] += 2.5
        signals_map["term_paper"].append("Essay/term-paper structure (Introduction + References without empirical Methodology/Abstract).")

    # Survey / Literature Review scoring
    if survey_cues:
        scores["survey_review"] += 4.2 + min(4.5, len(survey_cues) * 1.1)
        signals_map["survey_review"].append(f"Survey/review markers detected: {', '.join(survey_cues[:4])}.")
    if "related_work" in section_set and "methodology" not in section_set and "results" not in section_set:
        scores["survey_review"] += 2.0
        signals_map["survey_review"].append("Focuses on Literature Review without primary experimental Results.")

    # Technical Report scoring
    if tech_cues:
        scores["technical_report"] += 4.0 + min(4.5, len(tech_cues) * 1.1)
        signals_map["technical_report"].append(f"Technical-report markers detected: {', '.join(tech_cues[:4])}.")
    if "methodology" in section_set and "results" in section_set and "references" not in section_set and "citations" not in section_set:
        scores["technical_report"] += 1.8
        signals_map["technical_report"].append("Architecture/evaluation sections without formal academic bibliography.")

    # Tie-breaker prefers default research_paper when academic anchors are strong
    best_type = max(scores.keys(), key=lambda k: (round(scores[k], 3), k == DEFAULT_DOCUMENT_TYPE))
    top_score = scores[best_type]
    second_score = sorted(scores.values(), reverse=True)[1]
    margin = max(0.0, top_score - second_score)
    confidence = round(min(0.97, 0.52 + min(0.3, top_score / 25.0) + min(0.15, margin / 6.0)), 2) if top_score > 0 else 0.5

    effective_type = best_type if req == "auto" else req
    effective_spec = DOCUMENT_TYPE_SPECS[effective_type]
    detected_spec = DOCUMENT_TYPE_SPECS[best_type]

    missing_sections = [s for s in effective_spec.expected_sections if s not in section_set]
    matched_expected = [s for s in effective_spec.expected_sections if s in section_set]

    reasons = list(signals_map[best_type])
    if not reasons:
        reasons.append(f"Matched sections ({', '.join(detected_sections) or 'none'}) align closest with {detected_spec.label}.")

    return {
        "selected_type": req,
        "selected_label": "Auto-Detect Manuscript Type" if req == "auto" else effective_spec.label,
        "effective_type": effective_type,
        "effective_label": effective_spec.label,
        "detected_type": best_type,
        "detected_label": detected_spec.label,
        "detection_mode": "auto" if req == "auto" else "manual",
        "confidence": confidence,
        "matches_selected": effective_type == best_type,
        "matched_sections": detected_sections,
        "matched_expected_sections": matched_expected,
        "missing_sections": missing_sections,
        "type_signals": reasons,
        "all_scores": {k: round(v, 2) for k, v in scores.items()},
    }


def validate_document_structure(
    text: str,
    *,
    document_type: str = DEFAULT_DOCUMENT_TYPE,
    min_signals: int = 2,
) -> tuple[bool, list[str], str]:
    """
    Validate that extracted manuscript text matches the selected document type
    (default: research_paper). Returns (is_valid, detected_signals, reason).
    """
    cleaned = text.strip()
    if not cleaned:
        return True, [], "Empty or image-only document."

    req = (document_type or DEFAULT_DOCUMENT_TYPE).strip().lower()
    if req == "auto":
        req = classify_document_type(cleaned, requested_type="auto")["detected_type"]
    elif req not in DOCUMENT_TYPE_SPECS:
        raise ValueError(
            f"Unsupported document_type '{document_type}'. Supported: {sorted(DOCUMENT_TYPE_SPECS) + ['auto']}"
        )

    spec = DOCUMENT_TYPE_SPECS[req]
    detected = [name for name, pat in RESEARCH_SECTION_PATTERNS if pat.search(cleaned)]
    has_anchor = any(sig in spec.required_anchors for sig in detected)

    if req == "thesis" and _THESIS_CUE_PATTERN.search(cleaned) and (len(detected) >= 1 or len(cleaned.split()) >= 20):
        return True, detected, f"Valid {spec.label} structure detected."

    if len(detected) >= min_signals and has_anchor:
        return True, detected, f"Valid {spec.label} structure detected."

    if req == "research_paper":
        return (
            False,
            detected,
            "Uploaded document does not appear to be a research paper "
            "(missing academic sections such as Abstract, Introduction, Literature/Related Work, Methodology, Results, or References).",
        )

    return (
        False,
        detected,
        f"Uploaded document does not match expected {spec.label} structure "
        f"(expected sections such as {', '.join(spec.expected_sections)}).",
    )


def is_research_paper(text: str, *, min_signals: int = 2) -> tuple[bool, list[str], str]:
    """Backwards-compatible research paper gate (defaults to document_type='research_paper')."""
    return validate_document_structure(text, document_type=DEFAULT_DOCUMENT_TYPE, min_signals=min_signals)
