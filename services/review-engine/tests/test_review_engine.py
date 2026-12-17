"""Tests for the 6 review dimensions, SaaS scoring engine, and page metering."""

from __future__ import annotations

from services.review_engine_bridge import ensure_review_engine_registered

ensure_review_engine_registered()

from services.review_engine.dimensions import (
    citations,
    grammar,
    methodology,
    novelty,
    reproducibility,
    structure,
)
from services.review_engine.report_generation.generator import ReviewReportGenerator
from services.review_engine.scoring.scorer import (
    SaaSScoringEngine,
    compute_dimension_score,
    compute_page_metering,
    score_to_band,
)

STRONG_MANUSCRIPT = """
Abstract
We propose a novel retrieval-augmented paper review framework that outperforms prior work on academic quality evaluation.

Introduction
Evaluating scientific manuscripts requires systematic inspection of methodology and evidence [1, 2]. Unlike existing methods, our approach grounds every finding in manuscript excerpts (Smith et al., 2024).

Related Work
Previous studies in automated peer review [3, 4] often lacked prior-work comparison and reproducibility checks.

Methodology
We evaluate our approach on a benchmark dataset of 5,000 open-access papers (n = 5000) compared against strong state-of-the-art baselines. We report F1, accuracy, and p-value statistical significance alongside an ablation study and 5-fold cross-validation. We also discuss key limitations and threats to validity.

Results
As shown in Table 1 and Figure 2, our method achieves 91.4% accuracy (± 0.8) across all publishers. Our code is available at https://github.com/raly-ai/raly with random seed = 42, batch size 32, learning rate 1e-4, and GPU hardware details.

Conclusion
We presented an evidence-backed review system for academic quality scoring.

References
[1] Smith et al. (2024). Automated Review. 10.1145/3580305.3599123
[2] Doe et al. (2025). Open Access Corpus. arXiv:2501.01234
"""


def test_all_six_dimensions_on_strong_manuscript():
    res_g = grammar.assess(STRONG_MANUSCRIPT)
    res_s = structure.assess(STRONG_MANUSCRIPT)
    res_c = citations.assess(STRONG_MANUSCRIPT)
    res_m = methodology.assess(STRONG_MANUSCRIPT)
    res_n = novelty.assess(STRONG_MANUSCRIPT)
    res_r = reproducibility.assess(STRONG_MANUSCRIPT)

    for res in (res_g, res_s, res_c, res_m, res_n, res_r):
        assert 70.0 <= res["score"] <= 100.0
        assert 0.0 < res["confidence"] <= 1.0
        assert len(res["findings"]) >= 1
        for finding in res["findings"]:
            assert {"dimension", "severity", "location", "evidence", "recommendation", "confidence"} <= set(finding.keys())


def test_weak_manuscript_and_novelty_prior_work_policy():
    weak_text = (
        "We don't really use a lot of fancy methods and stuff is great. "
        "Our system is novel and the the best ever created without any comparison."
    )
    res_g = grammar.assess(weak_text)
    res_n = novelty.assess(weak_text, similarity_matches=[{"paper_id": "doi:10.1/old", "score": 0.91}])

    assert res_g["score"] < 80.0
    assert any("informal" in w.lower() or "repeated" in w.lower() for w in res_g["weaknesses"])
    assert any("prior-work" in f["recommendation"].lower() for f in res_n["findings"])
    assert any("not proof of plagiarism" in f["evidence"].lower() for f in res_n["findings"])


def test_research_paper_gate_accepts_academic_and_rejects_non_research():
    from services.review_engine.evidence.research_gate import is_research_paper

    ok, signals, _ = is_research_paper(STRONG_MANUSCRIPT)
    assert ok is True
    assert "abstract" in signals
    assert "introduction" in signals

    non_paper = (
        "Invoice #4421. Date: 2026-12-01. Billed to Acme Corp. "
        "Items: 2x Laptop Stand ($45), 1x USB-C Cable ($15). Total: $105.00."
    )
    ok_bad, bad_signals, reason = is_research_paper(non_paper)
    assert ok_bad is False
    assert len(bad_signals) < 2
    assert "does not appear to be a research paper" in reason

    generator = ReviewReportGenerator()
    import pytest

    with pytest.raises(ValueError, match="does not appear to be a research paper"):
        generator.review_text(paper_id="invoice-1", text=non_paper)


def test_saas_scoring_engine_normalization_and_metering():
    # Verify D = (sum(s_i) / (5 * n)) * 100
    assert compute_dimension_score([4, 5]) == 90.0
    assert compute_dimension_score([3, None]) == 60.0
    assert compute_dimension_score([None]) is None

    # Verify descriptive bands
    assert score_to_band(95.0) == "Excellent"
    assert score_to_band(80.0) == "Good"
    assert score_to_band(65.0) == "Needs improvement"
    assert score_to_band(45.0) == "Weak"
    assert score_to_band(30.0) == "Major concerns"

    engine = SaaSScoringEngine()
    assert round(engine.total_weight, 2) == 1.05
    assert round(sum(engine.normalized_weights.values()), 6) == 1.0

    generator = ReviewReportGenerator()
    report = generator.review_text(
        paper_id="doi:10.3390/test",
        text=STRONG_MANUSCRIPT,
        total_pages=10,
        paid_access=False,
    )
    assert 0.0 <= report["overall_score"] <= 100.0
    assert report["grade"] in {"Excellent", "Good", "Needs improvement", "Weak", "Major concerns"}
    assert "calibrated against human-reviewed papers" in report["calibration_disclaimer"]
    assert len(report["question_responses"]) == 12
    required_q_fields = {
        "paper_id",
        "review_dimension",
        "question_id",
        "question_text",
        "score",
        "evidence_quote",
        "page_number",
        "section_name",
        "supporting_source_dois",
        "recommendation",
        "confidence",
        "assessment_status",
        "model_version",
        "review_timestamp",
    }
    for qr in report["question_responses"]:
        assert required_q_fields <= set(qr.keys())
        assert 1 <= qr["score"] <= 5

    assert set(report["dimensions"].keys()) == {
        "grammar",
        "structure",
        "citations",
        "methodology",
        "novelty",
        "reproducibility",
    }
    assert report["total_pages"] == 10
    assert report["analyzed_pages"] == 10
    assert report["free_pages_used"] == 10
    assert report["billable_pages"] == 0
    assert report["billing_tier"] == "full_paper"
    assert report["suggested_decision"] in {"accept", "minor_revision", "major_revision", "reject"}

    full_metering = compute_page_metering(total_pages=10, paid_access=False)
    assert full_metering.analyzed_pages == 10
    assert full_metering.free_pages_used == 10
    assert full_metering.billable_pages == 0
    assert full_metering.billing_tier == "full_paper"


def test_domain_context_auto_and_manual_profiles():
    generator = ReviewReportGenerator()
    ml_report = generator.review_text(
        paper_id="ml-paper-1",
        text=STRONG_MANUSCRIPT,
        total_pages=6,
        paid_access=True,
        domain="auto",
    )
    ctx = ml_report["domain_context"]
    assert ctx["domain_id"] == "ai_ml"
    assert ctx["detection_mode"] == "auto"
    assert ctx["coverage_percent"] > 0
    assert any("[AI, Machine Learning & NLP]" in s for s in ml_report["strengths"])

    bio_report = generator.review_text(
        paper_id="bio-paper-1",
        text=STRONG_MANUSCRIPT,
        total_pages=6,
        paid_access=True,
        domain="biomedical",
    )
    assert bio_report["domain_context"]["domain_id"] == "biomedical"
    assert bio_report["domain_context"]["detection_mode"] == "manual"
    assert any("Ethics / IRB" in c["label"] for c in bio_report["domain_context"]["criteria_missing"])

    from services.review_engine.domain.profiles import list_domain_profiles
    from services.review_engine.dimensions import citations

    domain_ids = {d["id"] for d in list_domain_profiles()}
    assert {
        "finance_econ",
        "physics_chem",
        "climate_env",
        "law_policy",
        "robotics",
    } <= domain_ids

    cit_res = citations.assess(
        "Abstract: We evaluate [1] and [2] with DOI 10.1038/s41586-021-03819-2 "
        "and DOI 10.9999/broken-doi. References [1] 2024.",
        verify_doi_fn=lambda doi: doi == "10.1038/s41586-021-03819-2",
    )
    assert cit_res["metrics"]["verified_doi_count"] == 1
    assert cit_res["metrics"]["unverified_doi_count"] == 1


def test_document_type_classifier_and_selector():
    from services.review_engine.evidence.research_gate import (
        classify_document_type,
        list_document_types,
        validate_document_structure,
    )

    doc_types = list_document_types()
    assert doc_types[0]["id"] == "research_paper"
    assert doc_types[0]["is_default"] is True
    assert {"research_paper", "term_paper", "thesis", "survey_review", "technical_report", "auto"} <= {
        d["id"] for d in doc_types
    }

    # 1. Research paper with Literature & Results and Discussions
    rp_text = (
        "Abstract\nWe evaluate a new retrieval model.\n"
        "Introduction\nPrior work has gaps [1].\n"
        "Literature\nPrevious studies in retrieval.\n"
        "Methodology\nWe benchmark on MS MARCO.\n"
        "Results and Discussions\nTable 1 reports 92.1% accuracy.\n"
        "References\n[1] Smith 2024."
    )
    rp_ctx = classify_document_type(rp_text, requested_type="auto")
    assert rp_ctx["detected_type"] == "research_paper"
    assert "related_work" in rp_ctx["matched_sections"]
    assert "results" in rp_ctx["matched_sections"]

    # 2. Term paper without Abstract/Methodology
    tp_text = (
        "Term Paper for CS401 Coursework. Submitted to Professor Lee.\n"
        "Introduction\nThis essay analyzes algorithmic fairness.\n"
        "Literature Review\nSeveral scholars have debated fairness metrics (Doe, 2023).\n"
        "Conclusion\nWe summarize key policy takeaways.\n"
        "References\nDoe (2023) Ethics in AI."
    )
    tp_ctx = classify_document_type(tp_text, requested_type="term_paper")
    assert tp_ctx["detected_type"] == "term_paper"
    assert tp_ctx["matches_selected"] is True
    ok_tp, _, _ = validate_document_structure(tp_text, document_type="term_paper")
    assert ok_tp is True

    # 3. Thesis / Dissertation
    thesis_text = (
        "A Dissertation submitted in partial fulfillment of the degree of Doctor of Philosophy.\n"
        "Supervisor: Dr. Patel. Acknowledgements.\n"
        "Chapter 1 Introduction\nChapter 2 Literature Review\nChapter 3 Methodology\n"
        "Chapter 4 Results and Discussion\nBibliography\n[1] Alpha 2024."
    )
    th_ctx = classify_document_type(thesis_text, requested_type="thesis")
    assert th_ctx["detected_type"] == "thesis"
    assert th_ctx["matches_selected"] is True
    ok_th, _, _ = validate_document_structure(thesis_text, document_type="thesis")
    assert ok_th is True
