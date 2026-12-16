"""ReportLab building blocks shared by all report templates (brand styles, header/footer, tables)."""

from __future__ import annotations

import io
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

WINE = colors.HexColor("#6b1d3a")
WINE_900 = colors.HexColor("#4a1328")
BLUSH = colors.HexColor("#f8e5e8")
BLUSH_50 = colors.HexColor("#fdf5f6")
SLATE = colors.HexColor("#2e3c45")
INK = colors.HexColor("#1e292f")
INK_SOFT = colors.HexColor("#4f5f69")
MINT = colors.HexColor("#ddf3ea")
MINT_700 = colors.HexColor("#1f6b4a")
WARN_BG = colors.HexColor("#fff4dc")
WARN_INK = colors.HexColor("#7a4a00")
LINE = colors.HexColor("#e2dcde")

_base = getSampleStyleSheet()
STYLES = {
    "title": ParagraphStyle("title", parent=_base["Title"], fontName="Helvetica-Bold", fontSize=20,
                            leading=24, textColor=WINE, alignment=TA_LEFT, spaceAfter=4),
    "subtitle": ParagraphStyle("subtitle", parent=_base["Normal"], fontSize=10.5, leading=14, textColor=INK_SOFT),
    "h2": ParagraphStyle("h2", parent=_base["Heading2"], fontName="Helvetica-Bold", fontSize=13, leading=16,
                         textColor=WINE, spaceBefore=12, spaceAfter=5),
    "h3": ParagraphStyle("h3", parent=_base["Heading3"], fontName="Helvetica-Bold", fontSize=10.5, leading=13,
                         textColor=SLATE, spaceBefore=8, spaceAfter=3),
    "body": ParagraphStyle("body", parent=_base["Normal"], fontSize=9.2, leading=13, textColor=INK),
    "small": ParagraphStyle("small", parent=_base["Normal"], fontSize=7.8, leading=10.5, textColor=INK_SOFT),
    "cell": ParagraphStyle("cell", parent=_base["Normal"], fontSize=8.4, leading=10.5, textColor=INK),
    "note": ParagraphStyle("note", parent=_base["Normal"], fontSize=8.6, leading=12, textColor=WARN_INK,
                           backColor=WARN_BG, borderPadding=(6, 6, 6, 6), spaceBefore=6, spaceAfter=8),
    "badge": ParagraphStyle("badge", parent=_base["Normal"], fontSize=7.6, leading=9.5, textColor=MINT_700),
}

PROVENANCE_TEXT = {
    "measured": "Measured — FortyGuard tile temperatures",
    "derived": "Derived — calculated by HeatVision from measured FortyGuard data",
    "model": "Model-derived — FortyGuard environmental model output (env_params)",
    "unavailable": "Unavailable — not provided by the data source",
}


def p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, STYLES[style])


def provenance(kind: str) -> Paragraph:
    return p(f"<b>Data:</b> {PROVENANCE_TEXT[kind]}", "badge")


def note(text: str) -> Paragraph:
    return p(text, "note")


def image(png: bytes, width_in: float = 6.6) -> Image:
    img = Image(io.BytesIO(png))
    ratio = img.imageHeight / img.imageWidth
    img.drawWidth = width_in * inch
    img.drawHeight = width_in * inch * ratio
    return img


def table(rows: list[list], col_widths: list[float] | None = None, numeric_cols: tuple[int, ...] = ()) -> Table:
    """Header row on blush, zebra-free, hairline separators, numbers right-aligned."""
    data = [[c if not isinstance(c, str) else Paragraph(c, STYLES["cell"]) for c in r] for r in rows]
    t = Table(data, colWidths=[w * inch for w in col_widths] if col_widths else None, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), BLUSH),
        ("TEXTCOLOR", (0, 0), (-1, 0), WINE_900),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    for c in numeric_cols:
        style.append(("ALIGN", (c, 1), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(style))
    return t


def keep(*flowables):
    return KeepTogether(list(flowables))


def build_pdf(story: list, *, title: str, subtitle_footer: str) -> tuple[bytes, int]:
    """Render the story with a branded header band and a footer on every page."""
    buf = io.BytesIO()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pages = {"n": 0}

    def decorate(canvas, doc):
        pages["n"] = doc.page
        canvas.saveState()
        canvas.setFillColor(WINE)
        canvas.rect(0, LETTER[1] - 0.32 * inch, LETTER[0], 0.32 * inch, fill=1, stroke=0)
        canvas.setFillColor(BLUSH_50)
        canvas.setFont("Helvetica-Bold", 9)
        canvas.drawString(0.6 * inch, LETTER[1] - 0.21 * inch, "HeatVision AI")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(LETTER[0] - 0.6 * inch, LETTER[1] - 0.21 * inch, title[:90])
        canvas.setFillColor(INK_SOFT)
        canvas.setFont("Helvetica", 7)
        canvas.drawString(0.6 * inch, 0.4 * inch,
                          f"Temperature data: FortyGuard Temperature API. {subtitle_footer} Generated {generated}.")
        canvas.drawRightString(LETTER[0] - 0.6 * inch, 0.4 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=0.6 * inch, rightMargin=0.6 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.65 * inch, title=title,
                            author="HeatVision AI", subject="Urban temperature report")
    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buf.getvalue(), pages["n"]


__all__ = ["STYLES", "Spacer", "build_pdf", "image", "keep", "note", "p", "provenance", "table", "inch"]
