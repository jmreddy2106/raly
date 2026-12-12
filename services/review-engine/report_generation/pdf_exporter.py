"""Styled SaaS PDF exporter for Raly paper quality review reports."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fpdf import FPDF
from fpdf.enums import XPos, YPos

LOGO_PATH = Path(__file__).resolve().parent / "logo.png"

# Palette (RGB)
NAVY = (15, 23, 42)
SLATE = (71, 85, 105)
MUTED = (100, 116, 139)
PRIMARY = (37, 99, 235)
PRIMARY_LIGHT = (239, 246, 255)
BORDER = (203, 213, 225)
CARD_BG = (248, 250, 252)
WHITE = (255, 255, 255)

GREEN = (22, 163, 74)
GREEN_BG = (240, 253, 244)
AMBER = (217, 119, 6)
AMBER_BG = (255, 251, 235)
RED = (220, 38, 38)
RED_BG = (254, 242, 242)


def _safe_text(value: Any) -> str:
    """Convert arbitrary text to Latin-1 safe string for built-in PDF fonts."""
    text = str(value if value is not None else "")
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00b1": "+/-",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def _band_colors(band: str | None) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    b = (band or "").lower()
    if b in {"excellent", "good"}:
        return GREEN, GREEN_BG
    if b == "needs improvement":
        return AMBER, AMBER_BG
    if b in {"weak", "major concerns"}:
        return RED, RED_BG
    return SLATE, CARD_BG


class _RalyReportPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-13)
        self.set_draw_color(*BORDER)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(*MUTED)
        self.cell(
            0,
            5,
            _safe_text(
                f"Raly Research Intelligence  |  Automated Editorial & Quality Report  |  Page {self.page_no()}/{{nb}}"
            ),
            align="C",
        )


def _section_heading(pdf: FPDF, title: str, accent: tuple[int, int, int] = PRIMARY) -> None:
    if pdf.get_y() > 250:
        pdf.add_page()
    pdf.ln(3)
    y = pdf.get_y()
    pdf.set_fill_color(*accent)
    pdf.rect(pdf.l_margin, y, 3, 7, style="F")
    pdf.set_xy(pdf.l_margin + 6, y)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*NAVY)
    pdf.cell(pdf.epw - 6, 7, _safe_text(title), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(2)


def _write_wrapped(pdf: FPDF, text: str, height: float = 5, indent: float = 0) -> None:
    pdf.set_x(pdf.l_margin + indent)
    pdf.multi_cell(
        pdf.epw - indent,
        height,
        _safe_text(text),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )


def generate_review_pdf_bytes(review: dict[str, Any]) -> bytes:
    """Render a styled, multi-page PaperReview report dict into PDF bytes."""
    pdf = _RalyReportPDF()
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # 1. Branded Header Banner
    banner_h = 28
    pdf.set_fill_color(*NAVY)
    pdf.rect(0, 0, pdf.w, banner_h, style="F")

    text_x = pdf.l_margin
    if LOGO_PATH.exists():
        pdf.image(str(LOGO_PATH), x=pdf.l_margin, y=5, w=18, h=18)
        text_x = pdf.l_margin + 22

    pdf.set_xy(text_x, 6)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(*WHITE)
    pdf.cell(0, 7, "Raly - Paper Quality & Editorial Review Report", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.set_x(text_x)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(203, 213, 225)
    pdf.cell(
        0,
        5,
        _safe_text(
            f"Review ID: {review.get('review_id')}   |   Paper ID: {review.get('paper_id')}   |   "
            f"Rubric: {review.get('rubric_version', 'v1.0.0')}"
        ),
        new_x=XPos.LMARGIN,
        new_y=YPos.NEXT,
    )
    pdf.set_y(banner_h + 6)

    # 2. Executive KPI Summary Cards (4 columns)
    overall = review.get("overall_score")
    score_str = f"{overall:.1f} / 100" if isinstance(overall, (int, float)) else "N/A"
    grade = str(review.get("grade") or "N/A")
    band_fg, band_bg = _band_colors(grade)

    col_gap = 3
    card_w = (pdf.epw - 3 * col_gap) / 4
    card_h = 20
    y0 = pdf.get_y()

    cards = [
        ("OVERALL SCORE", score_str, PRIMARY, PRIMARY_LIGHT),
        ("QUALITY BAND", grade, band_fg, band_bg),
        (
            "PAGES SCANNED",
            f"{review.get('analyzed_pages', 0)} / {review.get('total_pages', 0)}",
            NAVY,
            CARD_BG,
        ),
        (
            "EDITOR DECISION",
            str(review.get("editor_decision") or f"AI: {review.get('suggested_decision') or 'Pending'}")
            .replace("_", " ")
            .title(),
            NAVY,
            CARD_BG,
        ),
    ]

    for idx, (label, val, fg, bg) in enumerate(cards):
        cx = pdf.l_margin + idx * (card_w + col_gap)
        pdf.set_fill_color(*bg)
        pdf.set_draw_color(*BORDER)
        pdf.rect(cx, y0, card_w, card_h, style="FD")
        pdf.set_xy(cx + 3, y0 + 3)
        pdf.set_font("Helvetica", "B", 7)
        pdf.set_text_color(*MUTED)
        pdf.cell(card_w - 6, 4, label)
        pdf.set_xy(cx + 3, y0 + 9)
        pdf.set_font("Helvetica", "B", 11)
        pdf.set_text_color(*fg)
        pdf.cell(card_w - 6, 7, _safe_text(val[:22]))

    pdf.set_y(y0 + card_h + 4)

    if review.get("editor_notes"):
        pdf.set_fill_color(*PRIMARY_LIGHT)
        pdf.set_draw_color(*PRIMARY)
        ny = pdf.get_y()
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*NAVY)
        pdf.set_xy(pdf.l_margin + 4, ny + 2)
        _write_wrapped(pdf, f"Editor Notes: {review['editor_notes']}", 5, indent=4)
        pdf.ln(2)

    if review.get("calibration_disclaimer"):
        pdf.set_fill_color(*AMBER_BG)
        pdf.set_draw_color(*AMBER)
        dy = pdf.get_y()
        pdf.rect(pdf.l_margin, dy, 2.5, 11, style="F")
        pdf.set_xy(pdf.l_margin + 5, dy + 1)
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(*SLATE)
        _write_wrapped(pdf, review["calibration_disclaimer"], 4.5, indent=5)
        pdf.ln(2)

    # 3. Dimension Breakdown with Visual Progress Bars
    _section_heading(pdf, "Dimension Breakdown", PRIMARY)
    dimensions = review.get("dimensions") or {}
    for idx, (key, dim) in enumerate(dimensions.items()):
        if not isinstance(dim, dict):
            continue
        if pdf.get_y() > 260:
            pdf.add_page()
        label = dim.get("label", key)
        d_score = dim.get("score")
        score_num = float(d_score) if isinstance(d_score, (int, float)) else 0.0
        d_str = f"{score_num:.1f}/100" if isinstance(d_score, (int, float)) else "N/A"
        band = str(dim.get("band", ""))
        wt = dim.get("percentage_weight", "")
        fg, _ = _band_colors(band)

        ry = pdf.get_y()
        if idx % 2 == 0:
            pdf.set_fill_color(*CARD_BG)
            pdf.rect(pdf.l_margin, ry, pdf.epw, 13, style="F")

        pdf.set_xy(pdf.l_margin + 2, ry + 1.5)
        pdf.set_font("Helvetica", "B", 9.5)
        pdf.set_text_color(*NAVY)
        pdf.cell(105, 5, _safe_text(label))

        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*fg)
        pdf.cell(0, 5, _safe_text(f"{d_str}  ({band}, wt {wt}%)"), align="R")

        # Progress bar
        bar_y = ry + 8
        bar_w = pdf.epw - 4
        pdf.set_fill_color(226, 232, 240)
        pdf.rect(pdf.l_margin + 2, bar_y, bar_w, 2.5, style="F")
        fill_w = max(0.0, min(bar_w, bar_w * (score_num / 100.0)))
        if fill_w > 0:
            pdf.set_fill_color(*fg)
            pdf.rect(pdf.l_margin + 2, bar_y, fill_w, 2.5, style="F")

        pdf.set_y(ry + 14)

    # 4. Strengths, Weaknesses, Recommendations
    for title, items, accent in (
        ("Key Strengths", review.get("strengths") or [], GREEN),
        ("Key Weaknesses", review.get("weaknesses") or [], AMBER),
        ("Actionable Recommendations", review.get("recommendations") or [], PRIMARY),
    ):
        if not items:
            continue
        _section_heading(pdf, title, accent)
        pdf.set_font("Helvetica", "", 9.5)
        pdf.set_text_color(*NAVY)
        for item in items:
            _write_wrapped(pdf, f"*  {item}", 5.2, indent=3)
            pdf.ln(0.8)

    # 5. Detailed Questionnaire Findings
    q_responses = review.get("question_responses") or []
    if q_responses:
        _section_heading(pdf, f"Detailed Questionnaire Findings ({len(q_responses)} Questions)", NAVY)
        for q in q_responses:
            if pdf.get_y() > 245:
                pdf.add_page()
            q_status = str(q.get("assessment_status", ""))
            q_fg, q_bg = _band_colors(q_status)
            hy = pdf.get_y()

            pdf.set_fill_color(*q_bg)
            pdf.set_draw_color(*BORDER)
            pdf.rect(pdf.l_margin, hy, pdf.epw, 7, style="FD")
            pdf.set_xy(pdf.l_margin + 2, hy + 1)
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(*NAVY)
            pdf.cell(
                120,
                5,
                _safe_text(f"[{q.get('question_id')}]  {str(q.get('review_dimension', '')).upper()}"),
            )
            pdf.set_text_color(*q_fg)
            pdf.cell(
                0,
                5,
                _safe_text(f"Score: {q.get('score')}/5  |  {q_status}"),
                align="R",
            )
            pdf.set_y(hy + 8)

            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(*NAVY)
            _write_wrapped(pdf, f"Q: {q.get('question_text')}", 4.8, indent=2)

            pdf.set_font("Helvetica", "I", 8.5)
            pdf.set_text_color(*SLATE)
            _write_wrapped(
                pdf,
                f"Evidence (Sec: {q.get('section_name')}, Page: {q.get('page_number')}): "
                f"\"{q.get('evidence_quote')}\"",
                4.5,
                indent=2,
            )

            pdf.set_font("Helvetica", "", 8.5)
            pdf.set_text_color(*NAVY)
            _write_wrapped(pdf, f"Recommendation: {q.get('recommendation')}", 4.5, indent=2)

            dois = q.get("supporting_source_dois") or []
            if dois:
                pdf.set_text_color(*PRIMARY)
                _write_wrapped(pdf, f"Supporting DOIs: {', '.join(dois)}", 4.5, indent=2)
            pdf.ln(2.5)

    return bytes(pdf.output())
