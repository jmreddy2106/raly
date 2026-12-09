"""Evidence-backed finding and dimension assessment models for Raly Review Engine."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

Severity = Literal["info", "low", "medium", "high", "critical"]


class Finding(BaseModel):
    """A single evidence-backed review finding."""

    dimension: str
    severity: Severity
    location: str
    evidence: str
    recommendation: str
    confidence: float = Field(ge=0.0, le=1.0)


class DimensionAssessment(BaseModel):
    """Structured output returned by each review dimension assessor."""

    dimension: str
    score: float = Field(ge=0.0, le=100.0)
    summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    findings: list[Finding] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


def extract_snippet(text: str, start: int = 0, length: int = 160) -> str:
    """Extract a clean whitespace-normalized excerpt from manuscript text."""
    cleaned = re.sub(r"\s+", " ", text[max(0, start) : max(0, start) + length]).strip()
    if len(cleaned) >= length - 5:
        return f"{cleaned}..."
    return cleaned or "[No excerpt available]"
