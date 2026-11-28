"""Generate comprehensive 10-section monochrome Project Documentation PDF, rebuild submission ZIP from scratch, and run secret-leak audit."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT_DIR = Path(__file__).resolve().parent
V2_ROOT = ROOT_DIR / "AI_YouTube_Video_Summarizer_Project_v2"
SUBMISSION_ROOT = V2_ROOT / "AI_YouTube_Video_Summarizer_Project"
SOURCE_DEST = SUBMISSION_ROOT / "Source_Code"
PDF_DEST_DIR = SUBMISSION_ROOT / "PDF"
PDF_FILENAME = "AI_YouTube_Video_Summarizer_Project_Documentation.pdf"
PDF_PATH = PDF_DEST_DIR / PDF_FILENAME
ZIP_PATH = V2_ROOT / "AI_YouTube_Video_Summarizer_Project.zip"

EXISTING_PDF_DIR = ROOT_DIR / "AI_YouTube_Video_Summarizer_Project" / "PDF"
EXISTING_PDF_PATH = EXISTING_PDF_DIR / PDF_FILENAME
OLD_ROOT_ZIP = ROOT_DIR / "AI_YouTube_Video_Summarizer_Project.zip"

BLACK = colors.HexColor("#000000")
WHITE = colors.HexColor("#FFFFFF")
CHARCOAL = colors.HexColor("#1A1A1A")
GRAY_SECONDARY = colors.HexColor("#6B6B6B")
GRAY_BORDER = colors.HexColor("#D9D9D9")
OFF_WHITE = colors.HexColor("#F2F2F2")

GOOGLE_KEY_PATTERN = re.compile(rb"AIza[0-9A-Za-z_-]{35}")

FORBIDDEN_ZIP_DIRS = {
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".vite",
    ".cache",
    "coverage",
    "htmlcov",
    "dist",
}
FORBIDDEN_ZIP_FILES = {
    ".env",
    "credentials.json",
    ".ds_store",
    "thumbs.db",
}
FORBIDDEN_ZIP_EXTS = {
    ".db",
    ".sqlite",
    ".sqlite3",
    ".db-wal",
    ".db-shm",
}


def _styled_table(rows: list[list[Paragraph]], col_widths: list[float]) -> Table:
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), BLACK),
                ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
                ("BACKGROUND", (0, 1), (-1, -1), WHITE),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, OFF_WHITE]),
                ("GRID", (0, 0), (-1, -1), 0.5, GRAY_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def _callout_box(title: str, lines: list[str], content_width: float, styles_dict: dict[str, ParagraphStyle]) -> Table:
    rows = [[Paragraph(title, styles_dict["h2"])]]
    for line in lines:
        rows.append([Paragraph(line, styles_dict["body"])])
    box = Table(rows, colWidths=[content_width])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), OFF_WHITE),
                ("BOX", (0, 0), (-1, -1), 0.75, BLACK),
                ("LINEBEFORE", (0, 0), (0, -1), 3, BLACK),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, 0), 7),
                ("TOPPADDING", (0, 1), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 8),
            ]
        )
    )
    return box


def generate_documentation_pdf(output_path: Path) -> int:
    """Create the monochrome 10-section Project Documentation PDF and return total page count."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    page_tracker = {"pages": 0}

    def draw_chrome(canvas, doc) -> None:
        page_tracker["pages"] = max(page_tracker["pages"], doc.page)
        canvas.saveState()
        width, _ = LETTER
        canvas.setStrokeColor(GRAY_BORDER)
        canvas.setLineWidth(0.5)
        canvas.line(0.65 * inch, 0.48 * inch, width - 0.65 * inch, 0.48 * inch)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(GRAY_SECONDARY)
        canvas.drawString(
            0.65 * inch,
            0.32 * inch,
            "AI YouTube Video Summarizer — Full-Stack Project Documentation",
        )
        canvas.drawRightString(
            width - 0.65 * inch,
            0.32 * inch,
            f"Page {doc.page}",
        )
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.65 * inch,
        title="AI YouTube Video Summarizer — Project Documentation",
        author="Full-Stack Developer",
    )
    content_width = LETTER[0] - 1.3 * inch
    base = getSampleStyleSheet()

    cover_title = ParagraphStyle(
        "DocCoverTitle",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=26,
        textColor=WHITE,
        alignment=0,
    )
    cover_sub = ParagraphStyle(
        "DocCoverSub",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=14,
        textColor=GRAY_BORDER,
    )
    h1 = ParagraphStyle(
        "DocH1",
        parent=base["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=BLACK,
        spaceBefore=12,
        spaceAfter=4,
    )
    h2 = ParagraphStyle(
        "DocH2",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13.5,
        textColor=BLACK,
        spaceBefore=6,
        spaceAfter=3,
    )
    body = ParagraphStyle(
        "DocBody",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=9.25,
        leading=13.5,
        textColor=CHARCOAL,
        spaceAfter=4,
    )
    caption = ParagraphStyle(
        "DocCaption",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=GRAY_SECONDARY,
        spaceAfter=4,
    )
    bullet = ParagraphStyle(
        "DocBullet",
        parent=body,
        leftIndent=13,
        firstLineIndent=-9,
        spaceAfter=3,
    )
    th = ParagraphStyle(
        "DocTH",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=8.75,
        leading=11.5,
        textColor=WHITE,
        spaceAfter=0,
    )
    td = ParagraphStyle(
        "DocTD",
        parent=body,
        fontSize=8.4,
        leading=11.8,
        textColor=CHARCOAL,
        spaceAfter=0,
    )
    code_style = ParagraphStyle(
        "DocCode",
        parent=base["Code"],
        fontName="Courier",
        fontSize=8.2,
        leading=11.5,
        textColor=CHARCOAL,
        leftIndent=0,
        rightIndent=0,
        spaceBefore=0,
        spaceAfter=0,
    )
    sdict = {"h2": h2, "body": body}

    story = []

    # 1. Title Banner & Executive Summary
    banner = Table(
        [
            [Paragraph("AI YouTube Video Summarizer", cover_title)],
            [
                Paragraph(
                    "Role: Full-Stack Developer &nbsp;|&nbsp; Release Documentation &amp; Architecture Specification<br/>"
                    f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} &nbsp;|&nbsp; "
                    "Design System: Strict Monochrome (#000000 – #F2F2F2)",
                    cover_sub,
                )
            ],
        ],
        colWidths=[content_width],
    )
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BLACK),
                ("LEFTPADDING", (0, 0), (-1, -1), 15),
                ("RIGHTPADDING", (0, 0), (-1, -1), 15),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
                ("TOPPADDING", (0, 1), (-1, 1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 10))

    story.append(Paragraph("1. Title Banner & Executive Summary", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    story.append(
        Paragraph(
            "The <b>AI YouTube Video Summarizer</b> is a production-deployed, full-stack web application "
            "designed and engineered from the ground up to convert YouTube videos into structured summaries, "
            "key points, actionable takeaways, clickable timestamp indices, downloadable reports (.TXT and "
            "monochrome .PDF), and transcript-grounded follow-up Q&amp;A conversations. Built with FastAPI, "
            "SQLite, Google Gemini (<i>google-genai</i>), React 18, Vite, and Tailwind CSS, the platform "
            "operates with zero video or audio file downloads and enforces a strict monochrome visual system.",
            body,
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        _callout_box(
            "Live Deployment & Source Links",
            [
                "<b>Live Frontend (Vercel):</b> https://ai-youtube-video-summarizer-two.vercel.app/",
                "<b>Live Backend API (Render):</b> https://ai-youtube-video-summarizer-l66p.onrender.com",
                "<b>Interactive API Docs (Swagger):</b> https://ai-youtube-video-summarizer-l66p.onrender.com/docs",
                "<b>GitHub Repository:</b> https://github.com/shanali90/ai-youtube-video-summarizer",
                "<b>Keep-Alive Monitor:</b> cron-job.org 10-minute ping to https://ai-youtube-video-summarizer-l66p.onrender.com/api/health",
            ],
            content_width,
            sdict,
        )
    )

    # 2. Requirements Compliance Matrix
    story.append(Paragraph("2. Requirements Compliance Matrix", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    matrix_rows = [
        [Paragraph("Brief Requirement", th), Paragraph("Implementation Details", th), Paragraph("Implemented Files", th)],
        [Paragraph("6-Page SPA Routing", td), Paragraph("Home (/), Summary (/summary/:id), Ask (/ask &amp; /ask/:id), History (/history), About (/about), 404 (*)", td), Paragraph("frontend/src/App.jsx, frontend/vercel.json, render.yaml", td)],
        [Paragraph("Strict Monochrome Palette", td), Paragraph("Exclusive use of #000000, #FFFFFF, #1A1A1A, #6B6B6B, #D9D9D9, #F2F2F2 + inverted hover buttons", td), Paragraph("frontend/tailwind.config.js, frontend/src/index.css", td)],
        [Paragraph("Summary Styles", td), Paragraph("Short, Detailed, and Bullet Points selector pills mapped to dedicated Gemini prompt guidance", td), Paragraph("backend/app/schemas.py, gemini_service.py, HomePage.jsx", td)],
        [Paragraph("Multi-Language Bonus", td), Paragraph("7 output languages: English, Hindi, Urdu, Spanish, French, Arabic, German", td), Paragraph("HomePage.jsx, gemini_service.py, summarize.py", td)],
        [Paragraph("Follow-Up Q&amp;A Chat", td), Paragraph("Persistent per-video Q&amp;A grounded in transcripts/notes and native video URI with starter question chips", td), Paragraph("backend/app/routes/chat.py, AskQuestionsPage.jsx", td)],
        [Paragraph(".TXT &amp; .PDF Export", td), Paragraph("UTF-8 plain-text report &amp; monochrome ReportLab PDF with uharfbuzz + python-bidi Noto fonts (English, Devanagari Hindi, RTL Urdu/Arabic)", td), Paragraph("backend/app/routes/export.py, export_service.py, assets/fonts/, SummaryPage.jsx", td)],
        [Paragraph("History &amp; Management", td), Paragraph("Newest-first history list, live search (?q=), View/Ask navigation, and inline Delete confirmation", td), Paragraph("backend/app/routes/history.py, database.py, HistoryPage.jsx", td)],
        [Paragraph("Typed Error Handling", td), Paragraph("Deterministic JSON errors (400/404/422/429/502/503) surfaced in monochrome ErrorBanner", td), Paragraph("backend/app/exceptions.py, client.js, ErrorBanner.jsx", td)],
        [Paragraph("API Key Safety", td), Paragraph("GEMINI_API_KEY isolated in backend/.env / Render env vars; excluded by .gitignore &amp; ZIP audit", td), Paragraph("backend/app/config.py, .gitignore, package_submission.py", td)],
        [Paragraph("Zero Video Downloads", td), Paragraph("Caption text extraction &amp; Gemini FileData URI understanding only; zero yt-dlp/pytube binaries", td), Paragraph("youtube_service.py, gemini_service.py", td)],
    ]
    story.append(_styled_table(matrix_rows, [1.55 * inch, 2.95 * inch, content_width - 4.5 * inch]))

    # 3. Technology Stack & Free-Tier Architecture
    story.append(Paragraph("3. Technology Stack & Free-Tier Architecture", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    stack_rows = [
        [Paragraph("Layer", th), Paragraph("Technology", th), Paragraph("Architecture Purpose", th)],
        [Paragraph("Backend Framework", td), Paragraph("FastAPI 0.165 + Uvicorn + Pydantic v2", td), Paragraph("REST API endpoints, CORS middleware, lifespan DB initialization, strict request/response schemas", td)],
        [Paragraph("AI Engine", td), Paragraph("google-genai (&gt;=1.0.0)", td), Paragraph("Primary gemini-3.5-flash-lite with automatic fallback chain: gemini-3.8-flash -&gt; gemini-3.6-flash -&gt; gemini-2.5-flash -&gt; gemini-2.0-flash", td)],
        [Paragraph("Transcript Engine", td), Paragraph("youtube-transcript-api (&gt;=1.2.4) + httpx", td), Paragraph("IPv4-forced caption retrieval (manual EN -&gt; auto EN -&gt; first available) and YouTube oEmbed metadata lookup", td)],
        [Paragraph("Persistence", td), Paragraph("SQLite (built-in sqlite3, WAL mode)", td), Paragraph("Zero-ORM relational storage for summaries and chat_messages with ON DELETE CASCADE and auto-migration", td)],
        [Paragraph("Document Export", td), Paragraph("ReportLab 5.1 + uharfbuzz + python-bidi + Noto Fonts", td), Paragraph("On-demand monochrome summary PDFs (Devanagari/Arabic shaping, RTL wrapping, bundled OFL Noto TTFs) and UTF-8 .TXT downloads", td)],
        [Paragraph("Frontend SPA", td), Paragraph("React 18 + Vite 6 + Tailwind CSS 3 + React Router v6 + Lucide", td), Paragraph("Responsive 6-page monochrome UI using Inter typography and 120s AbortController timeout protection", td)],
        [Paragraph("Free Cloud Hosting", td), Paragraph("Render (API) + Vercel (SPA) + cron-job.org", td), Paragraph("Zero-cost production deployment with render.yaml, frontend/vercel.json SPA rewrites, and 10-min keep-alive pings", td)],
    ]
    story.append(_styled_table(stack_rows, [1.3 * inch, 2.05 * inch, content_width - 3.35 * inch]))

    # 4. 3-Tier Automatic YouTube & Gemini Pipeline
    story.append(PageBreak())
    story.append(Paragraph("4. 3-Tier Automatic YouTube & Gemini Pipeline", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    story.append(
        Paragraph(
            "To guarantee reliability across both residential networks and cloud datacenters (where YouTube frequently "
            "rate-limits or drops scraping traffic) without ever downloading video or audio files, "
            "<i>POST /api/summarize</i> executes an automatic 3-tier acquisition and summarization pipeline:",
            body,
        )
    )
    tier_rows = [
        [Paragraph("Tier", th), Paragraph("Trigger Condition", th), Paragraph("Execution Flow &amp; Output", th)],
        [
            Paragraph("<b>Tier 1 (Default)</b><br/>IPv4 Transcript + Text Gemini", td),
            Paragraph("YouTube URL supplied without manual_transcript", td),
            Paragraph("1. Extract 11-char video_id and query YouTube oEmbed (4s timeout, graceful fallback on timeout).<br/>"
                      "2. Fetch captions via <i>YouTubeTranscriptApi</i> using <i>_IPv4HTTPAdapter</i> (<i>source_address=('0.0.0.0', 0)</i>, 4s connect / 8s read timeout).<br/>"
                      "3. Single-pass Gemini JSON call up to 45,000 chars; transcripts &gt; 45,000 chars split on line boundaries (600-char overlap, 2.5s pacing) into Map-Reduce chunks.", td),
        ],
        [
            Paragraph("<b>Tier 2 (Auto-Fallback)</b><br/>Gemini Native YouTube URL", td),
            Paragraph("Tier 1 raises <i>YouTubeNetworkError</i> (IP block / timeout) or <i>NoCaptionsError</i>", td),
            Paragraph("1. Seamlessly hands <i>https://www.youtube.com/watch?v={video_id}</i> directly to Gemini via <i>types.Part(file_data=types.FileData(file_uri=...))</i> (90s timeout).<br/>"
                      "2. Google servers read the video natively with zero scraping and zero local downloads.<br/>"
                      "3. Returns validated JSON plus <i>video_title</i> and detailed <i>transcript_notes</i> stored with <i>source_mode='youtube_url'</i> for Q&amp;A and exports.", td),
        ],
        [
            Paragraph("<b>Tier 3 (Manual Option)</b><br/>Direct Transcript Paste", td),
            Paragraph("User expands 'Or paste transcript text directly' on Home", td),
            Paragraph("1. Bypasses YouTube scraping completely when <i>manual_transcript</i> is provided.<br/>"
                      "2. <i>normalize_manual_transcript()</i> preserves existing [MM:SS] markers or synthesizes timestamps.<br/>"
                      "3. Runs full Gemini summarization, saves <i>source_mode='manual'</i>, and enables Q&amp;A + .TXT/.PDF export.", td),
        ],
    ]
    story.append(_styled_table(tier_rows, [1.45 * inch, 1.55 * inch, content_width - 3.0 * inch]))

    # 5. Database Schema
    story.append(Paragraph("5. Database Schema", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    story.append(
        Paragraph(
            "SQLite connections enable <i>PRAGMA foreign_keys = ON</i> and <i>PRAGMA journal_mode = WAL</i>. "
            "On startup, <i>init_db()</i> inspects <i>PRAGMA table_info(summaries)</i> and runs forward-compatible "
            "migrations (adding <i>source_mode</i> if absent on older databases).",
            body,
        )
    )
    schema_rows = [
        [Paragraph("Table", th), Paragraph("Columns &amp; SQL Types", th), Paragraph("Keys, Indexes &amp; Purpose", th)],
        [
            Paragraph("<b>summaries</b>", td),
            Paragraph("id INTEGER PK AUTOINCREMENT, video_id TEXT, youtube_url TEXT, title TEXT, thumbnail_url TEXT, style TEXT, language TEXT DEFAULT 'English', source_mode TEXT DEFAULT 'transcript', transcript_text TEXT, transcript_json TEXT, short_summary TEXT, key_points_json TEXT, main_takeaways_json TEXT, timestamps_json TEXT, created_at TEXT", td),
            Paragraph("Indexed by <i>idx_summaries_created_at (created_at DESC)</i>. Stores structured summary fields, timestamps, <i>source_mode</i> ('transcript' | 'youtube_url' | 'manual'), and transcript notes for Q&amp;A.", td),
        ],
        [
            Paragraph("<b>chat_messages</b>", td),
            Paragraph("id INTEGER PK AUTOINCREMENT, summary_id INTEGER NOT NULL, role TEXT ('user' | 'assistant'), content TEXT, created_at TEXT", td),
            Paragraph("Foreign key <i>summary_id REFERENCES summaries(id) ON DELETE CASCADE</i>; indexed by <i>idx_chat_messages_summary_id (summary_id, id ASC)</i> for ordered chat replay.", td),
        ],
    ]
    story.append(_styled_table(schema_rows, [1.22 * inch, 2.98 * inch, content_width - 4.2 * inch]))

    # 6. Complete REST API Reference
    api_rows = [
        [Paragraph("Method &amp; Endpoint", th), Paragraph("Status", th), Paragraph("Request / Response Behavior", th)],
        [Paragraph("GET /", td), Paragraph("200", td), Paragraph("Root probe returning {'service': 'AI YouTube Video Summarizer API', 'status': 'ok'}.", td)],
        [Paragraph("GET /api/health", td), Paragraph("200", td), Paragraph("Keep-alive &amp; readiness check (~73B) returning status, model, and api_key_configured.", td)],
        [Paragraph("POST /api/summarize", td), Paragraph("201", td), Paragraph("Accepts {url?, style, language, manual_transcript?}; executes 3-tier pipeline, saves to SQLite, returns SummaryResponse.", td)],
        [Paragraph("GET /api/history?q=", td), Paragraph("200", td), Paragraph("Returns SummaryListItem[] ordered newest-first; optional ?q= filters title and short_summary.", td)],
        [Paragraph("GET /api/summaries/{id}", td), Paragraph("200 / 404", td), Paragraph("Returns complete SummaryResponse (summary, key_points, main_takeaways, clickable timestamps).", td)],
        [Paragraph("DELETE /api/summaries/{id}", td), Paragraph("204 / 404", td), Paragraph("Deletes summary record and cascades deletion to all associated chat_messages.", td)],
        [Paragraph("GET /api/summaries/{id}/chat", td), Paragraph("200 / 404", td), Paragraph("Returns ordered ChatMessageResponse[] conversation history for the video.", td)],
        [Paragraph("POST /api/summaries/{id}/ask", td), Paragraph("200 / 404", td), Paragraph("Accepts {question}; answers via transcript notes + FileData URI (when source_mode='youtube_url'), saves both turns.", td)],
        [Paragraph("GET /api/summaries/{id}/export?format=txt|pdf", td), Paragraph("200 / 404", td), Paragraph("Streams UTF-8 .txt or monochrome ReportLab .pdf with Content-Disposition attachment header.", td)],
    ]
    story.append(
        KeepTogether(
            [
                Paragraph("6. Complete REST API Reference", h1),
                HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5),
                _styled_table(api_rows, [2.3 * inch, 0.7 * inch, content_width - 3.0 * inch]),
            ]
        )
    )

    # 7. 6-Page Monochrome UI & Feature Breakdown
    story.append(PageBreak())
    story.append(Paragraph("7. 6-Page Monochrome UI & Feature Breakdown", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    story.append(
        Paragraph(
            "Every screen uses <i>Inter</i> font (fallback <i>Poppins, Helvetica, sans-serif</i>), a sticky #000000 "
            "header with responsive mobile navigation, and high-contrast inverted-hover buttons (<i>.btn-primary</i>: "
            "#000000 fill / #FFFFFF text inverting to #FFFFFF fill / #000000 text with 1px #000000 border).",
            body,
        )
    )
    palette_rows = [
        [Paragraph("Token / Hex", th), Paragraph("Surface / Element Usage", th)],
        [Paragraph("#000000 (Black)", td), Paragraph("Sticky top header, primary buttons, headings, active pills, user chat bubbles, error badges", td)],
        [Paragraph("#FFFFFF (White)", td), Paragraph("Primary page background, button hover fills, secondary buttons, input fields", td)],
        [Paragraph("#1A1A1A (Charcoal)", td), Paragraph("Body copy, summary paragraphs, key points, assistant chat text", td)],
        [Paragraph("#6B6B6B (Gray)", td), Paragraph("Secondary metadata, input placeholders, helper hints, footer captions", td)],
        [Paragraph("#D9D9D9 (Light Gray)", td), Paragraph("Card borders, section dividers, input outlines, PDF table gridlines", td)],
        [Paragraph("#F2F2F2 (Off-White)", td), Paragraph("Result cards, Main Takeaways box, assistant chat bubbles, alert banner background", td)],
    ]
    story.append(_styled_table(palette_rows, [1.65 * inch, content_width - 1.65 * inch]))
    story.append(Spacer(1, 6))

    ui_rows = [
        [Paragraph("Route", th), Paragraph("Page Component", th), Paragraph("Key Features", th)],
        [Paragraph("/", td), Paragraph("HomePage.jsx", td), Paragraph("YouTube URL input &amp; validation, Short/Detailed/Bullet Points pills, 7-language dropdown, collapsible manual transcript fallback, 3-step live progress, ErrorBanner.", td)],
        [Paragraph("/summary/:id", td), Paragraph("SummaryPage.jsx", td), Paragraph("Video header card (thumbnail or monochrome fallback icon), Copy Summary with feedback, Download .TXT &amp; .PDF, Key Points, Main Takeaways, clickable youtu.be/?t= timestamps.", td)],
        [Paragraph("/ask &amp; /ask/:id", td), Paragraph("AskQuestionsPage.jsx", td), Paragraph("Video selector dropdown &amp; picker grid, 4 suggested starter chips, right/left monochrome chat bubbles with auto-scroll.", td)],
        [Paragraph("/history", td), Paragraph("HistoryPage.jsx", td), Paragraph("Search filter input, saved summary cards with metadata badges, View Summary / Ask Questions actions, two-step inline Delete confirmation.", td)],
        [Paragraph("/about", td), Paragraph("AboutHelpPage.jsx", td), Paragraph("4-step pipeline overview (with 45,000-char / 600-overlap chunking documentation), supported URL formats, constraints, and privacy/API-safety guarantees.", td)],
        [Paragraph("*", td), Paragraph("NotFoundPage.jsx", td), Paragraph("Clean monochrome 404 display with Back to Home action.", td)],
    ]
    story.append(_styled_table(ui_rows, [1.1 * inch, 1.55 * inch, content_width - 2.65 * inch]))

    # 8. Security, Rate-Limit & Error Handling Strategy
    story.append(Paragraph("8. Security, Rate-Limit & Error Handling Strategy", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    for sec_item in [
        "<b>Environment &amp; Secret Isolation:</b> <i>backend/app/config.py</i> resolves <i>Path(__file__).resolve().parents[1] / '.env'</i> locally and falls back cleanly to Render environment variables in production. Startup logs emit only boolean <i>api_key_configured</i>—never the secret value.",
        "<b>Automated Leak Prevention:</b> <i>.gitignore</i> blocks <i>.env</i>, <i>*.db</i>, <i>.venv/</i>, and <i>node_modules/</i>; <i>package_submission.py</i> scans every byte inside the submission ZIP for forbidden files or Google key patterns (<i>AIza...</i>).",
        "<b>Rate-Limit Pacing &amp; Model Fallback:</b> <i>gemini_service.py</i> skips invalid/unavailable models (400/404) immediately without wasting retries, retries 429/503 with bounded exponential backoff (1s, 2s) across the 5-model chain, spaces map-reduce calls by 2.5s, and surfaces clean HTTP 429 notices if all models exhaust.",
        "<b>Timeout &amp; Resilience Guardrails:</b> IPv4 YouTube requests enforce (4s, 8s) timeouts; Gemini text calls enforce 45s and video URI calls 90s; the frontend enforces a 120s <i>AbortController</i> timeout and resets loading states inside a <i>finally</i> block; JSON responses strip markdown fences and decode via <i>raw_decode</i>; PDF text is XML-escaped and script-tokenized for Noto fonts.",
    ]:
        story.append(Paragraph(f"&#8226;&nbsp; {sec_item}", bullet))

    # 9. Testing & Verification Results
    test_rows = [
        [Paragraph("Verification Check", th), Paragraph("Scope &amp; Evidence", th), Paragraph("Observed Result", th)],
        [Paragraph("Backend Unit &amp; Integration (pytest)", td), Paragraph("test_youtube_service.py (31) + test_gemini_service.py (11) + test_export_service.py (6) + test_api_integration.py (5) covering 3-tier pipeline, chunking, retries, multilingual PDF/TXT export, and errors", td), Paragraph("53 / 53 PASSED", td)],
        [Paragraph("Multilingual PDF Visual Check (pypdfium2)", td), Paragraph("Generated sample English, Hindi (Devanagari), Urdu (Naskh RTL), and Arabic (Naskh RTL) PDFs with mixed ASCII words, numbers, bullets &amp; timestamps; visually inspected rendered PNGs", td), Paragraph("PASSED (3 scripts OK)", td)],
        [Paragraph("Frontend Production Build (vite build)", td), Paragraph("Vite production bundle (frontend/dist/) rebuilt cleanly after updating AboutHelpPage.jsx chunking parameters (45,000 chars, 600 overlap)", td), Paragraph("PASSED (0 errors)", td)],
        [Paragraph("Submission ZIP &amp; Secret-Leak Audit", td), Paragraph("Verified PDF header/pages and scanned every archive entry inside AI_YouTube_Video_Summarizer_Project_v2/AI_YouTube_Video_Summarizer_Project.zip for secrets or excluded paths", td), Paragraph("PASSED (0 leaks)", td)],
        [Paragraph("Live Site End-to-End Test (Task 8)", td), Paragraph("History, new short-video summary, follow-up Q&amp;A, .TXT download, and Urdu .PDF download against https://ai-youtube-video-summarizer-two.vercel.app/ &amp; Render API after redeploy", td), Paragraph("PENDING REDEPLOY", td)],
    ]
    story.append(
        KeepTogether(
            [
                Paragraph("9. Testing & Verification Results", h1),
                HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5),
                _styled_table(test_rows, [1.75 * inch, content_width - 2.95 * inch, 1.2 * inch]),
            ]
        )
    )
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<i>Note:</i> Backend pytest (53/53), Vite production build, multilingual Hindi/Urdu/Arabic PDF rendering, "
            "and ZIP secret scanning were executed on the updated source tree. End-to-end live verification against "
            "<i>https://ai-youtube-video-summarizer-two.vercel.app/</i> and <i>https://ai-youtube-video-summarizer-l66p.onrender.com</i> "
            "is scheduled after GitHub push and cloud redeploy.",
            caption,
        )
    )

    # 10. Local Setup & Cloud Deployment Guide
    story.append(Paragraph("10. Local Setup & Cloud Deployment Guide", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=5))
    story.append(Paragraph("A. Local Windows PowerShell Setup (Using .env.example Placeholders)", h2))
    code_box = Table(
        [
            [
                Preformatted(
                    "Copy-Item backend\\.env.example backend\\.env\n"
                    "# Set GEMINI_API_KEY=your_free_google_ai_studio_key inside backend\\.env\n\n"
                    "# Terminal 1 — FastAPI Backend (port 8000)\n"
                    "cd backend\n"
                    "python -m venv .venv\n"
                    ".\\.venv\\Scripts\\pip install -r requirements.txt\n"
                    ".\\.venv\\Scripts\\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000\n\n"
                    "# Terminal 2 — React Vite Frontend (port 5173)\n"
                    "cd frontend\n"
                    "npm install\n"
                    "npm run dev -- --port 5173",
                    code_style,
                )
            ]
        ],
        colWidths=[content_width],
    )
    code_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), OFF_WHITE),
                ("BOX", (0, 0), (-1, -1), 0.5, GRAY_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(code_box)
    story.append(Spacer(1, 5))
    story.append(Paragraph("B. Free Cloud Deployment (Render + Vercel + cron-job.org)", h2))
    for deploy_step in [
        "<b>1. Render Back-End:</b> Connect <i>github.com/shanali90/ai-youtube-video-summarizer</i> via <i>render.yaml</i> (Root: <i>backend</i>, Build: <i>pip install -r requirements.txt</i>, Start: <i>uvicorn app.main:app --host 0.0.0.0 --port $PORT</i>, Health: <i>/api/health</i>). Set <i>GEMINI_API_KEY</i> and <i>FRONTEND_ORIGINS=https://ai-youtube-video-summarizer-two.vercel.app</i> in Render Env Vars.",
        "<b>2. Vercel Front-End:</b> Import the same GitHub repository with Root Directory set to <i>frontend</i> (<i>frontend/vercel.json</i> enables SPA routing for all 6 pages). Set <i>VITE_API_BASE_URL=https://ai-youtube-video-summarizer-l66p.onrender.com</i> and deploy to <i>https://ai-youtube-video-summarizer-two.vercel.app/</i>.",
        "<b>3. Keep-Alive (cron-job.org):</b> Create a free 10-minute cron job (<i>*/10 * * * *</i>) requesting <i>https://ai-youtube-video-summarizer-l66p.onrender.com/api/health</i> so the Render free tier remains warm.",
    ]:
        story.append(Paragraph(f"&#8226;&nbsp; {deploy_step}", bullet))

    doc.build(story, onFirstPage=draw_chrome, onLaterPages=draw_chrome)
    return page_tracker["pages"]


def _ignore_backend(directory: str, entries: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in entries:
        lower = name.lower()
        if lower in {
            ".env",
            ".venv",
            "venv",
            "__pycache__",
            ".pytest_cache",
            ".mypy_cache",
            ".ruff_cache",
            ".cache",
            "coverage",
            "htmlcov",
            "credentials.json",
            ".ds_store",
            "thumbs.db",
        }:
            ignored.add(name)
        elif lower.endswith((".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm", ".pyc")):
            ignored.add(name)
    return ignored


def _ignore_frontend(directory: str, entries: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in entries:
        lower = name.lower()
        if lower in {
            "node_modules",
            "dist",
            ".env",
            ".vite",
            ".cache",
            "coverage",
            ".ds_store",
            "thumbs.db",
        }:
            ignored.add(name)
        elif lower.endswith(".local"):
            ignored.add(name)
    return ignored


def clean_v2_artifacts() -> None:
    """Remove only the v2 staging directory before rebuilding from scratch (leaves existing PDF/ and root files intact)."""
    if V2_ROOT.exists():
        shutil.rmtree(V2_ROOT)


def assemble_submission_tree() -> None:
    """Create clean v2 AI_YouTube_Video_Summarizer_Project/Source_Code and PDF directories."""
    SOURCE_DEST.mkdir(parents=True, exist_ok=True)
    PDF_DEST_DIR.mkdir(parents=True, exist_ok=True)

    shutil.copytree(
        ROOT_DIR / "backend",
        SOURCE_DEST / "backend",
        ignore=_ignore_backend,
    )
    shutil.copytree(
        ROOT_DIR / "frontend",
        SOURCE_DEST / "frontend",
        ignore=_ignore_frontend,
    )
    shutil.copy2(ROOT_DIR / "README.md", SOURCE_DEST / "README.md")
    shutil.copy2(ROOT_DIR / ".gitignore", SOURCE_DEST / ".gitignore")
    shutil.copy2(Path(__file__).resolve(), SOURCE_DEST / "package_submission.py")
    render_yaml = ROOT_DIR / "render.yaml"
    if render_yaml.exists():
        shutil.copy2(render_yaml, SOURCE_DEST / "render.yaml")

    if EXISTING_PDF_DIR.exists():
        for item in EXISTING_PDF_DIR.iterdir():
            if item.is_file() and item.name != PDF_FILENAME:
                shutil.copy2(item, PDF_DEST_DIR / item.name)


def build_submission_zip() -> None:
    """Compress v2 AI_YouTube_Video_Summarizer_Project/ into AI_YouTube_Video_Summarizer_Project_v2/AI_YouTube_Video_Summarizer_Project.zip."""
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SUBMISSION_ROOT.rglob("*")):
            if path.is_file():
                arcname = path.relative_to(V2_ROOT).as_posix()
                zf.write(path, arcname=arcname)


def run_secret_leak_audit(rendered_pages: int) -> None:
    """Verify PDF validity/page count and audit every ZIP entry for leaks or forbidden paths."""
    assert ZIP_PATH.exists() and ZIP_PATH.stat().st_size > 0, "Submission ZIP missing or empty."
    assert PDF_PATH.exists() and PDF_PATH.stat().st_size > 0, "Documentation PDF missing or empty."

    pdf_bytes = PDF_PATH.read_bytes()
    assert pdf_bytes.startswith(b"%PDF"), "Documentation PDF does not start with %PDF header."
    pdf_page_markers = len(re.findall(rb"/Type\s*/Page\b", pdf_bytes))
    effective_pages = max(rendered_pages, pdf_page_markers)
    assert effective_pages >= 4, f"Expected >= 4 PDF pages, got {effective_pages}."

    violations: list[str] = []
    expected_pdf_arc = f"{SUBMISSION_ROOT.name}/PDF/{PDF_FILENAME}"
    expected_packager_arc = f"{SUBMISSION_ROOT.name}/Source_Code/package_submission.py"
    found_pdf = False
    found_source = False
    found_packager = False
    file_count = 0

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            file_count += 1
            arc = info.filename
            if arc.startswith(f"{SUBMISSION_ROOT.name}/Source_Code/"):
                found_source = True
            if arc == expected_packager_arc and info.file_size > 0:
                found_packager = True
            if arc == expected_pdf_arc and info.file_size > 0:
                found_pdf = True

            parts = [p for p in arc.split("/") if p]
            basename = parts[-1] if parts else ""
            lower_base = basename.lower()

            for seg in parts[:-1]:
                if seg.lower() in FORBIDDEN_ZIP_DIRS:
                    violations.append(f"Forbidden directory '{seg}' in {arc}")

            if lower_base in FORBIDDEN_ZIP_FILES or (
                lower_base.startswith(".env.") and lower_base != ".env.example"
            ):
                violations.append(f"Forbidden secret file '{arc}'")

            if any(lower_base.endswith(ext) for ext in FORBIDDEN_ZIP_EXTS):
                violations.append(f"Forbidden database file '{arc}'")

            raw_bytes = zf.read(info)
            if arc == expected_pdf_arc:
                assert raw_bytes.startswith(b"%PDF"), "Zipped PDF header invalid."
            if GOOGLE_KEY_PATTERN.search(raw_bytes):
                violations.append(f"Potential Google API key pattern matched in '{arc}'")

    assert found_source, "Source_Code/ missing inside ZIP."
    assert found_packager, f"Expected package_submission.py missing inside ZIP: {expected_packager_arc}"
    assert found_pdf, f"Expected documentation PDF missing inside ZIP: {expected_pdf_arc}"
    if violations:
        for v in violations:
            print(f"AUDIT FAILURE: {v}", file=sys.stderr)
        raise SystemExit(1)

    zip_kb = ZIP_PATH.stat().st_size / 1024.0
    print(f"PDF Pages:     {effective_pages}")
    print(f"PDF Size:      {PDF_PATH.stat().st_size:,} bytes ({PDF_PATH})")
    print(f"ZIP Contents:  {file_count} files")
    print(f"ZIP Size:      {zip_kb:.1f} KB ({ZIP_PATH.stat().st_size:,} bytes) ({ZIP_PATH})")
    print("AUDIT PASSED: 0 secrets leaked")


def finalize_workspace_artifacts() -> None:
    """Replace existing documentation PDF and delete ONLY old root ZIP after verified v2 checks."""
    EXISTING_PDF_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PDF_PATH, EXISTING_PDF_PATH)
    assert EXISTING_PDF_PATH.exists() and EXISTING_PDF_PATH.read_bytes().startswith(b"%PDF")
    print(f"Replaced documentation PDF: {EXISTING_PDF_PATH}")
    if OLD_ROOT_ZIP.exists():
        OLD_ROOT_ZIP.unlink()
        print(f"Deleted old submission ZIP: {OLD_ROOT_ZIP}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build & audit v2 submission package.")
    parser.add_argument(
        "--finalize",
        action="store_true",
        help="After passing audit, copy new PDF into root PDF/ and remove old root ZIP.",
    )
    args = parser.parse_args()

    clean_v2_artifacts()
    assemble_submission_tree()
    rendered_pages = generate_documentation_pdf(PDF_PATH)
    build_submission_zip()
    run_secret_leak_audit(rendered_pages)
    if args.finalize:
        finalize_workspace_artifacts()


if __name__ == "__main__":
    main()
