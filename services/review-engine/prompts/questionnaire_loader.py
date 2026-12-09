"""Loader for versioned review questionnaires (JSON config or database)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

QUESTIONNAIRE_PATH = Path(__file__).resolve().parent / "questionnaire_v1.json"


def load_questionnaire(path: Path | None = None) -> dict[str, Any]:
    """Load versioned questionnaire configuration from JSON file."""
    target = path or QUESTIONNAIRE_PATH
    return json.loads(target.read_text(encoding="utf-8"))
