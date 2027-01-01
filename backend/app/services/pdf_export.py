"""Editorial PDF export renderer for structured Veritas Research reports."""

import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.enums import AggregateClaimStatus, SourceAccessStatus
from app.schemas.report import ReportResponse

_CTRL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_INK = colors.HexColor("#111318")
_INK_SECONDARY = colors.HexColor("#374151")
_INK_MUTED = colors.HexColor("#6B7280")
_BORDER = colors.HexColor("#D1D5DB")
_CALLOUT_BG = colors.HexColor("#F3F4F6")

_STATUS_COLORS: dict[AggregateClaimStatus, tuple[colors.Color, colors.Color]] = {
    AggregateClaimStatus.SUPPORTED: (colors.HexColor("#065F46"), colors.HexColor("#ECFDF5")),
    AggregateClaimStatus.CONTRADICTED: (colors.HexColor("#991B1B"), colors.HexColor("#FEF2F2")),
    AggregateClaimStatus.DISPUTED: (colors.HexColor("#92400E"), colors.HexColor("#FFFBEB")),
    AggregateClaimStatus.UNSUPPORTED: (colors.HexColor("#374151"), colors.HexColor("#F3F4F6")),
    AggregateClaimStatus.NEEDS_REVIEW: (colors.HexColor("#1E40AF"), colors.HexColor("#EFF6FF")),
}


def _safe_text(text: str | None) -> str:
    if not text:
        return ""
    cleaned = _CTRL_CHARS_RE.sub("", text)
    return escape(cleaned).replace("\n", "<br/>")


def _draw_footer(canvas: object, doc: object) -> None:
    canvas.saveState()  # type: ignore[attr-defined]
    page_num = canvas.getPageNumber()  # type: ignore[attr-defined]
    canvas.setFont("Helvetica", 8)  # type: ignore[attr-defined]
    canvas.setFillColor(_INK_MUTED)  # type: ignore[attr-defined]
    canvas.drawString(  # type: ignore[attr-defined]
        0.75 * inch,
        0.45 * inch,
        "Veritas Research · Evidence-grounded report",
    )
    canvas.drawRightString(  # type: ignore[attr-defined]
        LETTER[0] - 0.75 * inch,
        0.45 * inch,
        f"Page {page_num}",
    )
    canvas.restoreState()  # type: ignore[attr-defined]


def render_report_pdf(report: ReportResponse) -> bytes:
    """Render a versioned structured ReportResponse as clean downloadable PDF bytes."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=report.title,
        author="Veritas Research",
    )

    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VeritasTitle",
        parent=base["Title"],
        fontName="Times-Bold",
        fontSize=20,
        leading=25,
        textColor=_INK,
        alignment=0,
        spaceAfter=8,
    )
    subtitle_style = ParagraphStyle(
        "VeritasSubtitle",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        textColor=_INK_SECONDARY,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "VeritasMeta",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=_INK_MUTED,
        spaceAfter=10,
    )
    note_style = ParagraphStyle(
        "VeritasNote",
        parent=base["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=8.5,
        leading=12,
        textColor=_INK_SECONDARY,
    )
    section_style = ParagraphStyle(
        "VeritasSection",
        parent=base["Heading2"],
        fontName="Times-Bold",
        fontSize=14,
        leading=18,
        textColor=_INK,
        spaceBefore=14,
        spaceAfter=6,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "VeritasBody",
        parent=base["Normal"],
        fontName="Times-Roman",
        fontSize=10.5,
        leading=15.5,
        textColor=_INK,
        spaceAfter=8,
    )
    claim_style = ParagraphStyle(
        "VeritasClaim",
        parent=base["Normal"],
        fontName="Times-Roman",
        fontSize=10,
        leading=14.5,
        textColor=_INK,
    )
    ref_style = ParagraphStyle(
        "VeritasRef",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=_INK_SECONDARY,
        spaceAfter=6,
    )

    story: list[object] = []

    story.append(Paragraph(_safe_text(report.title), title_style))
    story.append(
        Paragraph(
            f"<b>Research question:</b> {_safe_text(report.research_question)}",
            subtitle_style,
        )
    )
    meta_parts = [
        f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}",
        f"Version: v{report.version}",
    ]
    if report.model_name:
        meta_parts.append(f"Model: {report.model_name}")
    story.append(Paragraph(_safe_text("  |  ".join(meta_parts)), meta_style))

    disclaimer = Table(
        [
            [
                Paragraph(
                    "Note: Verification statuses describe collected source passages only, "
                    "not universal truth or complete literature coverage.",
                    note_style,
                )
            ]
        ],
        colWidths=[doc.width],
    )
    disclaimer.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _CALLOUT_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, _BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(disclaimer)
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=_BORDER, spaceAfter=6))

    ref_key_by_id = {ref.source_id: ref.citation_key for ref in report.references}

    for section in report.sections:
        story.append(Paragraph(_safe_text(section.title), section_style))
        for block in section.blocks:
            if block.block_type == "claim" and block.claim_status is not None:
                fg, bg = _STATUS_COLORS.get(block.claim_status, (_INK_SECONDARY, _CALLOUT_BG))
                label = block.claim_status.value.replace("_", " ").upper()
                cites = " ".join(
                    ref_key_by_id.get(sid, "") for sid in block.source_ids if sid in ref_key_by_id
                )
                cite_html = f"  <font color='#4B5563'>{_safe_text(cites)}</font>" if cites else ""
                inner = (
                    f"<font color='{fg.hexval()}'><b>[{label}]</b></font> "
                    f"{_safe_text(block.text)}{cite_html}"
                )
                tbl = Table([[Paragraph(inner, claim_style)]], colWidths=[doc.width])
                tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, -1), bg),
                            ("LINEBEFORE", (0, 0), (0, -1), 2.5, fg),
                            ("BOX", (0, 0), (-1, -1), 0.4, _BORDER),
                            ("LEFTPADDING", (0, 0), (-1, -1), 10),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                            ("TOPPADDING", (0, 0), (-1, -1), 6),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
                story.append(tbl)
                story.append(Spacer(1, 6))
            else:
                story.append(Paragraph(_safe_text(block.text), body_style))

    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.6, color=_BORDER, spaceAfter=4))
    story.append(Paragraph("References", section_style))

    if not report.references:
        story.append(Paragraph("No sources were collected for this session.", ref_style))
    else:
        for ref in report.references:
            authors = ", ".join(ref.authors) if ref.authors else "Authors unavailable"
            pub_date = ref.publication_date.isoformat() if ref.publication_date else "n.d."
            access_note = (
                " — <b>Abstract only: full paper not checked</b>"
                if ref.access_status == SourceAccessStatus.ABSTRACT_ONLY
                else ""
            )
            url_escaped = escape(ref.canonical_url)
            line = (
                f"<b>{_safe_text(ref.citation_key)}</b> {_safe_text(ref.title)}. "
                f"{_safe_text(authors)} ({_safe_text(pub_date)}). "
                f"Access: {_safe_text(ref.access_status.value)}{access_note}. "
                f"<link href='{url_escaped}' color='#1D4ED8'>{url_escaped}</link>"
            )
            story.append(Paragraph(line, ref_style))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buffer.getvalue()
