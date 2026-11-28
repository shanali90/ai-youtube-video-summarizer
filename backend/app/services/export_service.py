"""Plain-text (.txt) and monochrome PDF (.pdf) summary export builders."""

from __future__ import annotations

import re
from io import BytesIO
from typing import Any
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

BLACK = colors.HexColor("#000000")
WHITE = colors.HexColor("#FFFFFF")
CHARCOAL = colors.HexColor("#1A1A1A")
GRAY_SECONDARY = colors.HexColor("#6B6B6B")
GRAY_BORDER = colors.HexColor("#D9D9D9")
OFF_WHITE = colors.HexColor("#F2F2F2")


def safe_export_slug(title: str, video_id: str) -> str:
    """Create a filesystem-safe ASCII filename stem for export downloads."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", title).strip("_").lower()
    slug = slug[:48].strip("_")
    return slug or f"youtube_summary_{video_id}"


def build_txt_export(summary: dict[str, Any]) -> bytes:
    """Generate a clean UTF-8 plain-text report for a saved summary."""
    video_id = summary.get("video_id", "")
    lines = [
        "AI YOUTUBE VIDEO SUMMARIZER — SUMMARY REPORT",
        "=" * 60,
        f"Title:      {summary.get('title', 'Untitled Video')}",
        f"URL:        {summary.get('youtube_url', '')}",
        f"Style:      {summary.get('style', 'short')}",
        f"Language:   {summary.get('language', 'English')}",
        f"Created:    {summary.get('created_at', '')}",
        "",
        "SHORT SUMMARY",
        "-" * 60,
        str(summary.get("short_summary", "")).strip(),
        "",
        "KEY POINTS",
        "-" * 60,
    ]

    for idx, point in enumerate(summary.get("key_points", []), start=1):
        lines.append(f"{idx}. {point}")

    lines.extend(["", "MAIN TAKEAWAYS", "-" * 60])
    for takeaway in summary.get("main_takeaways", []):
        lines.append(f"- {takeaway}")

    timestamps = summary.get("timestamps", [])
    if timestamps:
        lines.extend(["", "KEY TIMESTAMPS", "-" * 60])
        for ts in timestamps:
            seconds = int(ts.get("seconds", 0))
            t_str = ts.get("time", "00:00")
            label = ts.get("label", "")
            lines.append(f"[{t_str}] {label} — https://youtu.be/{video_id}?t={seconds}")

    lines.append("")
    return "\n".join(lines).encode("utf-8")


def _xml_text(value: Any) -> str:
    return escape(str(value or "")).replace("\n", "<br/>")


def build_pdf_export(summary: dict[str, Any]) -> bytes:
    """Generate a crisp monochrome ReportLab PDF summary report."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=str(summary.get("title", "YouTube Video Summary")),
    )
    content_width = LETTER[0] - 1.3 * inch

    base_styles = getSampleStyleSheet()
    header_title_style = ParagraphStyle(
        "MonoHeaderTitle",
        parent=base_styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=20,
        textColor=WHITE,
        spaceAfter=2,
    )
    header_sub_style = ParagraphStyle(
        "MonoHeaderSub",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=GRAY_BORDER,
    )
    section_style = ParagraphStyle(
        "MonoSection",
        parent=base_styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=BLACK,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "MonoBody",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=CHARCOAL,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "MonoMeta",
        parent=base_styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=GRAY_SECONDARY,
        spaceAfter=6,
    )
    bullet_style = ParagraphStyle(
        "MonoBullet",
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-10,
        spaceAfter=4,
    )

    story: list[Any] = []

    # Monochrome Black Header Banner
    banner_table = Table(
        [
            [
                Paragraph(_xml_text(summary.get("title", "Untitled Video")), header_title_style),
            ],
            [
                Paragraph(
                    f"AI YouTube Video Summarizer &nbsp;|&nbsp; Style: {_xml_text(summary.get('style', 'short'))} "
                    f"&nbsp;|&nbsp; Language: {_xml_text(summary.get('language', 'English'))}",
                    header_sub_style,
                ),
            ],
        ],
        colWidths=[content_width],
    )
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BLACK),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("TOPPADDING", (0, 1), (-1, 1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 2),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            f"<b>Source URL:</b> {_xml_text(summary.get('youtube_url', ''))}<br/>"
            f"<b>Generated:</b> {_xml_text(summary.get('created_at', ''))}",
            meta_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=GRAY_BORDER, spaceAfter=8))

    # Short Summary
    story.append(Paragraph("SHORT SUMMARY", section_style))
    story.append(Paragraph(_xml_text(summary.get("short_summary", "")), body_style))

    # Key Points
    key_points = summary.get("key_points", [])
    if key_points:
        story.append(Paragraph("KEY POINTS", section_style))
        for point in key_points:
            story.append(Paragraph(f"&#8226;&nbsp; {_xml_text(point)}", bullet_style))

    # Main Takeaways inside Off-White (#F2F2F2) Box
    takeaways = summary.get("main_takeaways", [])
    if takeaways:
        story.append(Spacer(1, 8))
        box_rows = [[Paragraph("MAIN TAKEAWAYS", section_style)]]
        for item in takeaways:
            box_rows.append([Paragraph(f"&#8212;&nbsp; {_xml_text(item)}", body_style)])
        takeaway_box = Table(box_rows, colWidths=[content_width])
        takeaway_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), OFF_WHITE),
                    ("BOX", (0, 0), (-1, -1), 0.75, GRAY_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, 0), 6),
                    ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
                ]
            )
        )
        story.append(takeaway_box)

    # Key Timestamps
    timestamps = summary.get("timestamps", [])
    if timestamps:
        story.append(Paragraph("KEY TIMESTAMPS", section_style))
        ts_rows = [
            [
                Paragraph("<b>Time</b>", body_style),
                Paragraph("<b>Topic</b>", body_style),
            ]
        ]
        for ts in timestamps:
            ts_rows.append(
                [
                    Paragraph(_xml_text(ts.get("time", "00:00")), body_style),
                    Paragraph(_xml_text(ts.get("label", "")), body_style),
                ]
            )
        ts_table = Table(ts_rows, colWidths=[0.95 * inch, content_width - 0.95 * inch])
        ts_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), OFF_WHITE),
                    ("GRID", (0, 0), (-1, -1), 0.5, GRAY_BORDER),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(ts_table)

    doc.build(story)
    return buffer.getvalue()
