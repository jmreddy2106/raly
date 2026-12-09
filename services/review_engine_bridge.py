"""Registers `services.review_engine` as an importable Python package alias for `services/review-engine`."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


def ensure_review_engine_registered() -> None:
    """Register `services.review_engine` in sys.modules if not already present."""
    pkg_name = "services.review_engine"
    if pkg_name in sys.modules:
        return

    review_dir = Path(__file__).resolve().parent / "review-engine"
    init_file = review_dir / "__init__.py"
    spec = importlib.util.spec_from_file_location(
        pkg_name,
        init_file,
        submodule_search_locations=[str(review_dir)],
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load {pkg_name} from {init_file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[pkg_name] = module
    spec.loader.exec_module(module)
