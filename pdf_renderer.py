"""
pdf_renderer.py

Deterministic rendering: turns ANY GeneratedClaimDocument into a
document that actually looks like a claim form - a colored letterhead
band with the insurer's name, boxed sections with a shaded title bar,
gridded tables with a shaded label column, and a footer rule with a
page number - not a bare heading-plus-table dump. No LLM involved
anywhere in this file, and no per-domain code: every skill (and the
no-skill-matched fallback) goes through this one renderer.
"""

import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models import GeneratedClaimDocument

NAVY = colors.HexColor("#1c2b4a")
GOLD = colors.HexColor("#c9a35c")
TITLE_BAR = colors.HexColor("#e8edf5")
LABEL_COL = colors.HexColor("#f7f8fb")
ROW_ALT = colors.HexColor("#f4f6fa")
BORDER = colors.HexColor("#c7cede")

_styles = getSampleStyleSheet()
DOC_TITLE_STYLE = ParagraphStyle("DocTitle", parent=_styles["Title"], fontName="Helvetica-Bold", fontSize=15, textColor=NAVY, alignment=0, spaceAfter=0)
META_STYLE = ParagraphStyle("DocMeta", parent=_styles["Normal"], fontSize=9, textColor=colors.grey)
SECTION_TITLE_STYLE = ParagraphStyle("SectionTitle", parent=_styles["Normal"], fontName="Helvetica-Bold", fontSize=10, textColor=NAVY)
BODY_STYLE = ParagraphStyle("Body", parent=_styles["Normal"], fontSize=9.5, leading=13)
LABEL_STYLE = ParagraphStyle("Label", parent=BODY_STYLE, fontName="Helvetica-Bold")
HEADER_CELL_STYLE = ParagraphStyle("HeaderCell", parent=BODY_STYLE, textColor=colors.white, fontName="Helvetica-Bold")
DISCLAIMER_STYLE = ParagraphStyle("Disclaimer", parent=_styles["Normal"], fontSize=7.5, textColor=colors.grey, alignment=1, spaceBefore=10)

CONTENT_WIDTH = letter[0] - 1.5 * inch  # left+right margins of 0.75in each


def _letterhead_and_footer(insurer_name: str, claim_number: str):
    """Canvas callback SimpleDocTemplate invokes on every page - draws the
    colored letterhead band and the footer rule/page number directly on
    the canvas, independent of the flowable content below it."""

    def _draw(canvas, doc):
        canvas.saveState()
        page_width, page_height = letter

        band_height = 0.85 * inch
        canvas.setFillColor(NAVY)
        canvas.rect(0, page_height - band_height, page_width, band_height, stroke=0, fill=1)
        canvas.setFillColor(GOLD)
        canvas.rect(0, page_height - band_height - 0.045 * inch, page_width, 0.045 * inch, stroke=0, fill=1)

        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 15)
        canvas.drawString(0.75 * inch, page_height - 0.55 * inch, insurer_name.upper())
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(page_width - 0.75 * inch, page_height - 0.42 * inch, "CLAIM DOCUMENT")
        canvas.drawRightString(page_width - 0.75 * inch, page_height - 0.58 * inch, f"Ref: {claim_number}")

        canvas.setStrokeColor(BORDER)
        canvas.line(0.75 * inch, 0.62 * inch, page_width - 0.75 * inch, 0.62 * inch)
        canvas.setFillColor(colors.grey)
        canvas.setFont("Helvetica", 7.5)
        generated = datetime.datetime.now().strftime("%m/%d/%Y")
        canvas.drawString(0.75 * inch, 0.45 * inch, f"Generated {generated} - synthetic document for software testing only")
        canvas.drawRightString(page_width - 0.75 * inch, 0.45 * inch, f"Page {doc.page}")

        canvas.restoreState()

    return _draw


def _kv_flowable(pairs: list[tuple[str, str]]) -> Table:
    data = [[Paragraph(label, LABEL_STYLE), Paragraph(str(value), BODY_STYLE)] for label, value in pairs]
    table = Table(data, colWidths=[1.9 * inch, CONTENT_WIDTH - 1.9 * inch])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LABEL_COL),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def _line_items_table(headers: list[str], rows: list[list[str]]) -> Table:
    header_row = [Paragraph(h, HEADER_CELL_STYLE) for h in headers]
    data = [header_row] + [[Paragraph(str(cell), BODY_STYLE) for cell in row] for row in rows]

    table = Table(data, repeatRows=1, colWidths=[CONTENT_WIDTH / len(headers)] * len(headers))
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def _section_box(heading: str, inner) -> Table:
    """One 'form panel': a shaded title bar over a bordered content cell -
    this is what makes a section read as a real document panel instead of
    a bare heading floating above a table."""
    box = Table(
        [[Paragraph(heading.upper(), SECTION_TITLE_STYLE)], [inner]],
        colWidths=[CONTENT_WIDTH],
    )
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), TITLE_BAR),
                ("TOPPADDING", (0, 0), (0, 0), 6),
                ("BOTTOMPADDING", (0, 0), (0, 0), 6),
                ("LEFTPADDING", (0, 0), (0, 0), 8),
                ("TOPPADDING", (0, 1), (0, 1), 8),
                ("BOTTOMPADDING", (0, 1), (0, 1), 10),
                ("LEFTPADDING", (0, 1), (0, 1), 0),
                ("RIGHTPADDING", (0, 1), (0, 1), 0),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER),
                ("LINEBELOW", (0, 0), (0, 0), 0.75, BORDER),
            ]
        )
    )
    return box


def render_pdf(document: GeneratedClaimDocument, output_path: str) -> None:
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        topMargin=1.05 * inch,
        bottomMargin=0.85 * inch,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
    )

    story = [
        Paragraph(document.document_title, DOC_TITLE_STYLE),
        Paragraph(f"Claim Number: {document.claim_number}", META_STYLE),
        Spacer(1, 0.18 * inch),
    ]

    for section in document.sections:
        if section.table_headers and section.table_rows:
            inner = _line_items_table(section.table_headers, section.table_rows)
        else:
            inner = _kv_flowable([(f.label, f.value) for f in section.fields])
        story.append(_section_box(section.heading, inner))
        story.append(Spacer(1, 0.18 * inch))

    if document.summary_note:
        story.append(_section_box("Summary", Paragraph(document.summary_note, BODY_STYLE)))
        story.append(Spacer(1, 0.1 * inch))

    story.append(
        Paragraph(
            "SYNTHETIC / DUMMY DATA - generated for software testing purposes only. "
            "This is not a real claim, insurer, or individual.",
            DISCLAIMER_STYLE,
        )
    )

    letterhead = _letterhead_and_footer(document.organization_name, document.claim_number)
    doc.build(story, onFirstPage=letterhead, onLaterPages=letterhead)
