"""Plain-text (.txt) and monochrome PDF (.pdf) summary export builders with Indic/RTL shaping."""

from __future__ import annotations

import re
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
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

FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

FONT_LATIN = "NotoSans"
FONT_LATIN_BOLD = "NotoSans-Bold"
FONT_DEVANAGARI = "NotoDevanagari"
FONT_DEVANAGARI_BOLD = "NotoDevanagari-Bold"
FONT_ARABIC = "NotoNaskhArabic"
FONT_ARABIC_BOLD = "NotoNaskhArabic-Bold"

_FONTS_REGISTERED = False
_FONT_CHARMAPS: dict[str, set[int]] = {}


def _ensure_fonts_registered() -> None:
    """Register bundled open-license Noto TrueType fonts once with shaping enabled."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return

    font_specs = [
        (FONT_LATIN, "NotoSans-Regular.ttf"),
        (FONT_LATIN_BOLD, "NotoSans-Bold.ttf"),
        (FONT_DEVANAGARI, "NotoSansDevanagari-Regular.ttf"),
        (FONT_DEVANAGARI_BOLD, "NotoSansDevanagari-Bold.ttf"),
        (FONT_ARABIC, "NotoNaskhArabic-Regular.ttf"),
        (FONT_ARABIC_BOLD, "NotoNaskhArabic-Bold.ttf"),
    ]

    for font_name, filename in font_specs:
        font_path = FONTS_DIR / filename
        if not font_path.exists():
            raise FileNotFoundError(f"Bundled Noto font missing: {font_path}")
        tt = TTFont(font_name, str(font_path), shapable=True)
        pdfmetrics.registerFont(tt)
        _FONT_CHARMAPS[font_name] = set(tt.face.charToGlyph.keys())

    _FONTS_REGISTERED = True


def _is_devanagari_char(ch: str) -> bool:
    code = ord(ch)
    return 0x0900 <= code <= 0x097F or 0xA8E0 <= code <= 0xA8FF


def _is_arabic_char(ch: str) -> bool:
    code = ord(ch)
    return (
        0x0600 <= code <= 0x06FF
        or 0x0750 <= code <= 0x077F
        or 0x08A0 <= code <= 0x08FF
        or 0xFB50 <= code <= 0xFDFF
        or 0xFE70 <= code <= 0xFEFF
    )


def _has_devanagari(text: str) -> bool:
    return any(_is_devanagari_char(ch) for ch in text)


def _has_arabic(text: str) -> bool:
    return any(_is_arabic_char(ch) for ch in text)


def _is_rtl_language(language: str) -> bool:
    return language.strip().lower() in {"urdu", "arabic", "ur", "ar", "persian", "farsi"}


def _is_rtl_text(text: str, language: str = "English") -> bool:
    if _has_arabic(text):
        return True
    if _has_devanagari(text):
        return False
    return _is_rtl_language(language)


def _pick_script_font(text: str, language: str = "English", bold: bool = False) -> str:
    """Choose the primary Noto font for a text block."""
    lang = language.strip().lower()
    if _has_arabic(text) or lang in {"urdu", "arabic", "ur", "ar", "persian", "farsi"}:
        return FONT_ARABIC_BOLD if bold else FONT_ARABIC
    if _has_devanagari(text) or lang in {"hindi", "hi", "marathi", "sanskrit"}:
        return FONT_DEVANAGARI_BOLD if bold else FONT_DEVANAGARI
    return FONT_LATIN_BOLD if bold else FONT_LATIN


def _char_font(ch: str, script_font: str, latin_font: str) -> str:
    """Assign each non-whitespace char to a single font guaranteed to contain its glyph."""
    if _is_devanagari_char(ch):
        target = FONT_DEVANAGARI_BOLD if "Bold" in script_font else FONT_DEVANAGARI
        if ord(ch) in _FONT_CHARMAPS.get(target, set()):
            return target
    if _is_arabic_char(ch):
        target = FONT_ARABIC_BOLD if "Bold" in script_font else FONT_ARABIC
        if ord(ch) in _FONT_CHARMAPS.get(target, set()):
            return target

    # Keep digits & Latin letters in NotoSans so mixed English/numbers never box or break
    if ch.isascii() and (ch.isalnum() or ch in "-()[]/+@#&*$%_=<>\"';?!"):
        return latin_font

    if script_font != latin_font and ord(ch) in _FONT_CHARMAPS.get(script_font, set()):
        return script_font
    if ord(ch) in _FONT_CHARMAPS.get(latin_font, set()):
        return latin_font
    return script_font


def _split_pure_font_tokens(text: str, script_font: str, latin_font: str) -> list[tuple[str, str]]:
    """Split text into whitespace-delimited tokens where each token uses strictly ONE font.

    Keeps ASCII tokens (like '45,000', 'v3.5', '.PDF', 'backend/.env', '(2026)') intact in
    NotoSans, keeps pure Devanagari/Arabic words intact in their script font, and splits
    mixed script/ASCII boundaries cleanly to avoid ReportLab cross-font HarfBuzz gid mismatches.
    """
    raw_words = str(text or "").split()
    tokens: list[tuple[str, str]] = []

    for word in raw_words:
        has_script = _has_devanagari(word) or _has_arabic(word)
        if not has_script:
            # Pure ASCII/Latin/number/symbol token -> keep unbroken in NotoSans
            if all(ord(ch) in _FONT_CHARMAPS.get(latin_font, set()) for ch in word):
                tokens.append((latin_font, word))
                continue

        cur_chars: list[str] = []
        cur_font: str | None = None
        for ch in word:
            f = _char_font(ch, script_font, latin_font)
            if cur_font is not None and f != cur_font:
                tokens.append((cur_font, "".join(cur_chars)))
                cur_chars = [ch]
            else:
                cur_chars.append(ch)
            cur_font = f
        if cur_chars and cur_font is not None:
            tokens.append((cur_font, "".join(cur_chars)))

    return tokens


def _tokens_to_xml(tokens: list[tuple[str, str]]) -> str:
    if not tokens:
        return ""
    return " ".join(f'<font name="{font}">{escape(word)}</font>' for font, word in tokens)


def _measure_tokens_width(
    tokens: list[tuple[str, str]], font_size: float, default_font: str
) -> float:
    if not tokens:
        return 0.0
    xml = _tokens_to_xml(tokens)
    p = Paragraph(
        xml,
        ParagraphStyle(
            "_Measure",
            fontName=default_font,
            fontSize=font_size,
            leading=font_size * 1.4,
            shaping=1,
        ),
    )
    p.wrap(100000, 10000)
    return float(p.minWidth())


def _reorder_line_rtl_visual(tokens: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Reorder a single wrapped line's logical tokens into visual left-to-right RTL order.

    Uses python-bidi (UBA) over directional palindrome placeholders so HarfBuzz keeps
    each Arabic/Urdu word in logical character order while mixed English/numbers stay LTR.
    """
    if len(tokens) <= 1:
        return tokens

    # Strong RTL Arabic-letter alphabet for directional placeholders (3-char palindromes)
    ar_alpha = [chr(c) for c in range(0x0628, 0x063B)]  # 19 strong R letters (361 combinations)
    placeholders: list[str] = []
    token_map: dict[str, tuple[str, str]] = {}

    for idx, (font, word) in enumerate(tokens):
        is_rtl_tok = _has_arabic(word)
        is_ltr_tok = any("A" <= c <= "Z" or "a" <= c <= "z" or "0" <= c <= "9" for c in word)
        if is_rtl_tok and not is_ltr_tok:
            a, b = divmod(idx, len(ar_alpha))
            c = a % len(ar_alpha)
            tag = ar_alpha[c] + ar_alpha[b] + ar_alpha[c]
            # Ensure uniqueness even for very long lines
            while tag in token_map:
                b = (b + 1) % len(ar_alpha)
                tag = ar_alpha[c] + ar_alpha[b] + ar_alpha[c]
            placeholders.append(tag)
            token_map[tag] = (font, word)
        elif not is_ltr_tok and word in {"(", ")", "[", "]"}:
            # Mirror ASCII brackets explicitly in RTL context while preserving LTR tags
            mirrored = {"(": ")", ")": "(", "[": "]", "]": "["}[word]
            tag = f"P{idx:03d}P"
            placeholders.append(tag)
            token_map[tag] = (font, mirrored)
        else:
            tag = f"L{idx:03d}L"
            placeholders.append(tag)
            token_map[tag] = (font, word)

    visual_str = get_display(" ".join(placeholders), base_dir="R")
    visual_tags = visual_str.split(" ")
    return [token_map.get(tag, (FONT_LATIN, tag)) for tag in visual_tags]


def _make_shaped_paragraphs(
    text: str,
    style: ParagraphStyle,
    max_width: float,
    language: str = "English",
    bold: bool = False,
    bullet_prefix: str = "",
) -> list[Paragraph]:
    """Build ReportLab Paragraphs with HarfBuzz shaping and RTL line-wrapping when needed."""
    _ensure_fonts_registered()
    latin_font = FONT_LATIN_BOLD if bold else FONT_LATIN
    script_font = _pick_script_font(text, language=language, bold=bold)
    rtl = _is_rtl_text(text, language=language)

    raw_lines = str(text or "").splitlines() or [""]
    flowables: list[Paragraph] = []

    for line_idx, raw_line in enumerate(raw_lines):
        stripped = raw_line.strip()
        if not stripped:
            continue
        effective_line = (
            f"{bullet_prefix} {stripped}" if (bullet_prefix and line_idx == 0) else stripped
        )
        tokens = _split_pure_font_tokens(effective_line, script_font, latin_font)
        if not tokens:
            continue

        if not rtl:
            # LTR (English, Hindi/Devanagari, Spanish, French, German): native ReportLab wrapping + HarfBuzz shaping
            ltr_style = ParagraphStyle(
                f"{style.name}_ltr",
                parent=style,
                fontName=script_font,
                alignment=style.alignment,
                shaping=1,
            )
            flowables.append(Paragraph(_tokens_to_xml(tokens), ltr_style))
            continue

        # RTL (Urdu, Arabic): wrap logically to max_width, then order each line visually RTL via python-bidi
        rtl_style = ParagraphStyle(
            f"{style.name}_rtl",
            parent=style,
            fontName=script_font,
            alignment=TA_RIGHT,
            shaping=1,
        )

        # Measure space width conservatively
        space_w = _measure_tokens_width([(latin_font, "a"), (latin_font, "a")], style.fontSize, latin_font) - 2 * _measure_tokens_width([(latin_font, "a")], style.fontSize, latin_font)
        if space_w <= 0:
            space_w = style.fontSize * 0.28

        wrapped_lines: list[list[tuple[str, str]]] = []
        current_line: list[tuple[str, str]] = []
        current_width = 0.0

        for tok in tokens:
            tok_w = _measure_tokens_width([tok], style.fontSize, script_font)
            projected = tok_w if not current_line else current_width + space_w + tok_w
            if current_line and projected > max_width:
                wrapped_lines.append(current_line)
                current_line = [tok]
                current_width = tok_w
            else:
                current_line.append(tok)
                current_width = projected
        if current_line:
            wrapped_lines.append(current_line)

        for logical_tokens in wrapped_lines:
            visual_tokens = _reorder_line_rtl_visual(logical_tokens)
            flowables.append(Paragraph(_tokens_to_xml(visual_tokens), rtl_style))

    return flowables


def _make_bullet_flowable(
    text: str,
    bullet_char: str,
    style: ParagraphStyle,
    max_width: float,
    language: str = "English",
) -> Any:
    """Render a bulleted item with the bullet anchored cleanly on the reading-direction margin."""
    _ensure_fonts_registered()
    rtl = _is_rtl_text(text, language=language)
    bullet_w = 16.0
    text_w = max_width - bullet_w
    bullet_para = Paragraph(
        f'<font name="{FONT_LATIN}">{escape(bullet_char)}</font>',
        ParagraphStyle(
            "_BulletMark",
            parent=style,
            fontName=FONT_LATIN,
            alignment=TA_RIGHT if rtl else TA_LEFT,
            spaceBefore=0,
            spaceAfter=0,
        ),
    )
    text_paras = _make_shaped_paragraphs(
        text,
        ParagraphStyle(
            "_BulletBody",
            parent=style,
            leftIndent=0,
            rightIndent=0,
            spaceBefore=0,
            spaceAfter=2,
        ),
        max_width=text_w,
        language=language,
    ) or [Paragraph("", style)]

    row = [text_paras, bullet_para] if rtl else [bullet_para, text_paras]
    col_widths = [text_w, bullet_w] if rtl else [bullet_w, text_w]
    tbl = Table([row], colWidths=col_widths)
    tbl.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return tbl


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


def build_pdf_export(summary: dict[str, Any]) -> bytes:
    """Generate a crisp monochrome ReportLab PDF supporting Latin, Hindi, Urdu, and Arabic."""
    _ensure_fonts_registered()

    language = str(summary.get("language") or "English")
    title_text = str(summary.get("title") or "Untitled Video")

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title=title_text,
    )
    content_width = LETTER[0] - 1.3 * inch
    banner_inner_width = content_width - 28  # 14pt padding left & right
    takeaway_inner_width = content_width - 24  # 12pt padding left & right

    base_styles = getSampleStyleSheet()
    header_title_style = ParagraphStyle(
        "MonoHeaderTitle",
        parent=base_styles["Heading1"],
        fontName=FONT_LATIN_BOLD,
        fontSize=14.5,
        leading=20,
        textColor=WHITE,
        alignment=TA_LEFT,
        spaceAfter=2,
        shaping=1,
    )
    header_sub_style = ParagraphStyle(
        "MonoHeaderSub",
        parent=base_styles["Normal"],
        fontName=FONT_LATIN,
        fontSize=9,
        leading=12.5,
        textColor=GRAY_BORDER,
        shaping=1,
    )
    section_style = ParagraphStyle(
        "MonoSection",
        parent=base_styles["Heading2"],
        fontName=FONT_LATIN_BOLD,
        fontSize=11,
        leading=15,
        textColor=BLACK,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "MonoBody",
        parent=base_styles["Normal"],
        fontName=FONT_LATIN,
        fontSize=10,
        leading=16,
        textColor=CHARCOAL,
        spaceAfter=4,
        shaping=1,
    )
    meta_style = ParagraphStyle(
        "MonoMeta",
        parent=base_styles["Normal"],
        fontName=FONT_LATIN,
        fontSize=9,
        leading=13,
        textColor=GRAY_SECONDARY,
        spaceAfter=6,
    )
    bullet_style = ParagraphStyle(
        "MonoBullet",
        parent=body_style,
        leftIndent=10,
        spaceAfter=4,
    )
    rtl_bullet_style = ParagraphStyle(
        "MonoBulletRTL",
        parent=body_style,
        alignment=TA_RIGHT,
        rightIndent=10,
        spaceAfter=4,
    )

    story: list[Any] = []

    # Monochrome Black Header Banner (supports Hindi/Urdu/Arabic/mixed titles)
    title_paragraphs = _make_shaped_paragraphs(
        title_text,
        header_title_style,
        max_width=banner_inner_width,
        language=language,
        bold=True,
    ) or [Paragraph(escape(title_text), header_title_style)]

    subtitle_para = Paragraph(
        f"AI YouTube Video Summarizer &nbsp;|&nbsp; Style: {escape(str(summary.get('style', 'short')))} "
        f"&nbsp;|&nbsp; Language: {escape(language)}",
        header_sub_style,
    )
    banner_rows = [[p] for p in title_paragraphs] + [[subtitle_para]]
    banner_table = Table(banner_rows, colWidths=[content_width])
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BLACK),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            f"<b>Source URL:</b> {escape(str(summary.get('youtube_url', '')))}<br/>"
            f"<b>Generated:</b> {escape(str(summary.get('created_at', '')))}",
            meta_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1, color=GRAY_BORDER, spaceAfter=8))

    # Short Summary
    story.append(Paragraph("SHORT SUMMARY", section_style))
    story.extend(
        _make_shaped_paragraphs(
            str(summary.get("short_summary", "")),
            body_style,
            max_width=content_width,
            language=language,
        )
    )

    # Key Points
    key_points = summary.get("key_points", [])
    if key_points:
        story.append(Paragraph("KEY POINTS", section_style))
        for point in key_points:
            story.append(
                _make_bullet_flowable(
                    str(point),
                    "•",
                    body_style,
                    max_width=content_width,
                    language=language,
                )
            )

    # Main Takeaways inside Off-White (#F2F2F2) Box
    takeaways = summary.get("main_takeaways", [])
    if takeaways:
        story.append(Spacer(1, 8))
        box_rows: list[list[Any]] = [[Paragraph("MAIN TAKEAWAYS", section_style)]]
        for item in takeaways:
            box_rows.append(
                [
                    _make_bullet_flowable(
                        str(item),
                        "—",
                        body_style,
                        max_width=takeaway_inner_width,
                        language=language,
                    )
                ]
            )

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
                    ("TOPPADDING", (0, 1), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
                ]
            )
        )
        story.append(takeaway_box)

    # Key Timestamps
    timestamps = summary.get("timestamps", [])
    if timestamps:
        story.append(Paragraph("KEY TIMESTAMPS", section_style))
        time_col_w = 0.95 * inch
        topic_col_w = content_width - time_col_w
        topic_inner_w = topic_col_w - 16
        ts_rows: list[list[Any]] = [
            [
                Paragraph("<b>Time</b>", body_style),
                Paragraph("<b>Topic</b>", body_style),
            ]
        ]
        for ts in timestamps:
            time_str = str(ts.get("time", "00:00"))
            label_str = str(ts.get("label", ""))
            label_paras = _make_shaped_paragraphs(
                label_str,
                body_style,
                max_width=topic_inner_w,
                language=language,
            ) or [Paragraph("", body_style)]
            ts_rows.append(
                [
                    Paragraph(escape(time_str), body_style),
                    label_paras if len(label_paras) > 1 else label_paras[0],
                ]
            )

        ts_table = Table(ts_rows, colWidths=[time_col_w, topic_col_w])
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
