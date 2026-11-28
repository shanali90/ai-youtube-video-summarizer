"""Unit tests for multilingual PDF & TXT export shaping (English, Hindi, Urdu, Arabic)."""

from __future__ import annotations

import pytest

from app.services.export_service import (
    _reorder_line_rtl_visual,
    _split_pure_font_tokens,
    build_pdf_export,
    build_txt_export,
)


def _sample_payload(language: str, title: str, summary: str, kp: list[str], mt: list[str], ts: list[dict]) -> dict:
    return {
        "id": 1,
        "video_id": "QNEjh31zRyg",
        "youtube_url": "https://www.youtube.com/watch?v=QNEjh31zRyg",
        "title": title,
        "style": "short",
        "language": language,
        "created_at": "2026-11-29T03:00:00+00:00",
        "short_summary": summary,
        "key_points": kp,
        "main_takeaways": mt,
        "timestamps": ts,
    }


@pytest.mark.parametrize(
    "language,title,summary,kp,mt,ts",
    [
        (
            "English",
            "FastAPI 2026 & Gemini AI Tutorial",
            "Overview covering 45,000 chars and v3.5.",
            ["IPv4 transcript fetch", "SQLite WAL storage"],
            ["Keep API keys in backend/.env"],
            [{"time": "01:25", "seconds": 85, "label": "Live Demo"}],
        ),
        (
            "Hindi",
            "FastAPI 2026 और Gemini AI (v3.5) ट्यूटोरियल",
            "यह वीडियो FastAPI 2026 और 45,000 अक्षरों के सारांश को समझाता है।",
            ["youtube-transcript-api v1.2 से कैप्शन प्राप्त होते हैं।", "SQLite में डेटा सुरक्षित रहता है।"],
            ["API कुंजी केवल backend/.env में रखें।", "आप .TXT और .PDF डाउनलोड कर सकते हैं।"],
            [{"time": "01:25", "seconds": 85, "label": "Gemini 3.5 Flash Lite डेमो"}],
        ),
        (
            "Urdu",
            "FastAPI 2026 اور Google Gemini AI خلاصہ",
            "یہ ویڈیو FastAPI 2026 اور 45,000 حروف کے خلاصے کی وضاحت کرتی ہے۔",
            ["IPv4 کے ذریعے youtube-transcript-api کام کرتا ہے۔", "تمام ڈیٹا SQLite (WAL mode) میں محفوظ ہے۔"],
            ["API key کو backend/.env میں محفوظ رکھیں۔", "آپ .TXT اور .PDF رپورٹ ڈاؤن لوڈ کر سکتے ہیں۔"],
            [{"time": "01:25", "seconds": 85, "label": "Gemini AI اور Q&A ڈیمو (2026)"}],
        ),
        (
            "Arabic",
            "ملخص FastAPI 2026 ونموذج Google Gemini",
            "يشرح هذا الفيديو FastAPI 2026 ويدعم 45,000 حرف في تمريرة واحدة.",
            ["يتم جلب الترجمة عبر youtube-transcript-api بسرعة.", "تُحفظ النتائج في قاعدة SQLite بأمان."],
            ["احتفظ بمفتاح API داخل backend/.env دائماً.", "صدّر الملخص بصيغة .TXT أو .PDF بسهولة."],
            [{"time": "01:25", "seconds": 85, "label": "عرض Gemini 3.5 التوضيحي (2026)"}],
        ),
    ],
)
def test_build_pdf_and_txt_multilingual(
    language: str,
    title: str,
    summary: str,
    kp: list[str],
    mt: list[str],
    ts: list[dict],
) -> None:
    payload = _sample_payload(language, title, summary, kp, mt, ts)
    txt_bytes = build_txt_export(payload)
    assert title.encode("utf-8") in txt_bytes

    pdf_bytes = build_pdf_export(payload)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 5000


def test_split_pure_font_tokens_keeps_ascii_numbers_and_extensions_intact() -> None:
    from app.services.export_service import FONT_ARABIC, FONT_LATIN, _ensure_fonts_registered

    _ensure_fonts_registered()
    tokens = _split_pure_font_tokens("یہ 45,000 اور v3.5 یا .PDF ہے", FONT_ARABIC, FONT_LATIN)
    words = [w for _, w in tokens]
    assert "45,000" in words
    assert "v3.5" in words
    assert ".PDF" in words


def test_reorder_line_rtl_visual_preserves_mixed_ltr_runs() -> None:
    from app.services.export_service import FONT_ARABIC, FONT_LATIN

    logical = [
        (FONT_ARABIC, "یہ"),
        (FONT_LATIN, "FastAPI"),
        (FONT_LATIN, "2026"),
        (FONT_ARABIC, "ہے۔"),
    ]
    visual = _reorder_line_rtl_visual(logical)
    vis_words = [w for _, w in visual]
    # Visually left-to-right: 'ہے۔', 'FastAPI', '2026', 'یہ'
    assert vis_words == ["ہے۔", "FastAPI", "2026", "یہ"]
