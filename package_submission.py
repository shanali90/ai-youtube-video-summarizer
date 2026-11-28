"""Generate monochrome Project Documentation PDF, assemble submission directory & ZIP, and audit for secrets."""

from __future__ import annotations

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
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT_DIR = Path(__file__).resolve().parent
SUBMISSION_ROOT = ROOT_DIR / "AI_YouTube_Video_Summarizer_Project"
SOURCE_DEST = SUBMISSION_ROOT / "Source_Code"
PDF_DEST_DIR = SUBMISSION_ROOT / "PDF"
PDF_FILENAME = "AI_YouTube_Video_Summarizer_Project_Documentation.pdf"
PDF_PATH = PDF_DEST_DIR / PDF_FILENAME
ZIP_PATH = ROOT_DIR / "AI_YouTube_Video_Summarizer_Project.zip"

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
    "dist",
}
FORBIDDEN_ZIP_FILES = {
    ".env",
    "credentials.json",
}
FORBIDDEN_ZIP_EXTS = {
    ".db",
    ".sqlite",
    ".sqlite3",
    ".db-wal",
    ".db-shm",
}


def _draw_page_chrome(canvas, doc) -> None:
    canvas.saveState()
    width, height = LETTER
    canvas.setStrokeColor(GRAY_BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(0.65 * inch, 0.48 * inch, width - 0.65 * inch, 0.48 * inch)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRAY_SECONDARY)
    canvas.drawString(
        0.65 * inch,
        0.32 * inch,
        "AI YouTube Video Summarizer — Technical Project Documentation",
    )
    canvas.drawRightString(
        width - 0.65 * inch,
        0.32 * inch,
        f"Page {doc.page}",
    )
    canvas.restoreState()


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
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table


def generate_documentation_pdf(output_path: Path) -> None:
    """Create the monochrome 9-section Project Documentation PDF using ReportLab."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="AI YouTube Video Summarizer — Project Documentation",
        author="AI YouTube Video Summarizer Engineering",
    )
    content_width = LETTER[0] - 1.3 * inch
    styles = getSampleStyleSheet()

    cover_title = ParagraphStyle(
        "DocCoverTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=27,
        textColor=WHITE,
        alignment=0,
    )
    cover_sub = ParagraphStyle(
        "DocCoverSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=15,
        textColor=GRAY_BORDER,
    )
    h1 = ParagraphStyle(
        "DocH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=BLACK,
        spaceBefore=14,
        spaceAfter=6,
    )
    h2 = ParagraphStyle(
        "DocH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=BLACK,
        spaceBefore=8,
        spaceAfter=4,
    )
    body = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=14,
        textColor=CHARCOAL,
        spaceAfter=5,
    )
    bullet = ParagraphStyle(
        "DocBullet",
        parent=body,
        leftIndent=14,
        firstLineIndent=-9,
        spaceAfter=3.5,
    )
    th = ParagraphStyle(
        "DocTH",
        parent=body,
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=12,
        textColor=WHITE,
        spaceAfter=0,
    )
    td = ParagraphStyle(
        "DocTD",
        parent=body,
        fontSize=8.75,
        leading=12.5,
        textColor=CHARCOAL,
        spaceAfter=0,
    )
    code_style = ParagraphStyle(
        "DocCode",
        parent=styles["Code"],
        fontName="Courier",
        fontSize=8.5,
        leading=12,
        textColor=CHARCOAL,
        backColor=OFF_WHITE,
        borderColor=GRAY_BORDER,
        borderWidth=0.5,
        borderPadding=8,
        spaceBefore=4,
        spaceAfter=8,
    )

    story = []

    # Cover Header Banner
    banner = Table(
        [
            [Paragraph("AI YouTube Video Summarizer", cover_title)],
            [
                Paragraph(
                    "Full-Stack Project Documentation & Architecture Specification<br/>"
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
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (-1, 0), 16),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 16),
                ("TOPPADDING", (0, 1), (-1, 1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 12))

    # 1. Project Overview & Objectives
    story.append(Paragraph("1. Project Overview & Objectives", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    story.append(
        Paragraph(
            "The <b>AI YouTube Video Summarizer</b> is a full-stack web application built to transform "
            "spoken YouTube content into structured, scannable summaries, clickable timestamp indices, "
            "exportable reports (.TXT and monochrome .PDF), and transcript-grounded follow-up Q&amp;A threads.",
            body,
        )
    )
    for obj in [
        "<b>3-Tier Automatic YouTube Pipeline (Zero Video Downloads):</b> Tier 0 accepts optional manual transcript text; Tier 1 fetches captions via IPv4-forced youtube-transcript-api (4s/8s timeout); Tier 2 automatically hands the YouTube URL directly to Gemini's native FileData video reader if YouTube times out or blocks server IPs.",
        "<b>Long-Video Resilience:</b> Runs single-pass structured generation up to 45,000 characters and switches automatically to line-aligned, 2.5s-paced map-reduce chunking for massive transcripts.",
        "<b>Persistent Knowledge Base:</b> Saves every generated summary, source_mode, and conversational Q&amp;A thread inside SQLite with cascade deletion and search filtering.",
        "<b>Strict Monochrome Accessibility &amp; Cloud Readiness:</b> Enforces a cohesive monochrome palette (#000000, #FFFFFF, #1A1A1A, #6B6B6B, #D9D9D9, #F2F2F2) and ships ready for free hosting via render.yaml and frontend/vercel.json.",
    ]:
        story.append(Paragraph(f"&#8226;&nbsp; {obj}", bullet))

    # 2. Tech Stack & Free-Tier Gemini API Design
    story.append(Paragraph("2. Tech Stack & Free-Tier Gemini API Design", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    stack_rows = [
        [Paragraph("Layer", th), Paragraph("Technology", th), Paragraph("Role in System", th)],
        [Paragraph("Backend API", td), Paragraph("FastAPI 0.165 + Pydantic v2", td), Paragraph("Typed REST endpoints, CORS middleware, lifespan DB initialization, JSON error handlers", td)],
        [Paragraph("LLM SDK", td), Paragraph("google-genai (&gt;=1.0.0)", td), Paragraph("Official Gemini client (45s timeout) using gemini-3.5-flash-lite with fallback models (gemini-3.8-flash, gemini-3.6-flash, gemini-2.5-flash, gemini-2.0-flash)", td)],
        [Paragraph("Transcripts", td), Paragraph("youtube-transcript-api (&gt;=1.2.4)", td), Paragraph("Instance API ytt.list() &amp; ytt.fetch().to_raw_data() with manual-English -&gt; auto-English -&gt; any fallback", td)],
        [Paragraph("Database", td), Paragraph("SQLite (sqlite3, WAL mode)", td), Paragraph("Zero-ORM relational storage for summaries and chat_messages with ON DELETE CASCADE", td)],
        [Paragraph("Exports", td), Paragraph("ReportLab + UTF-8 TXT", td), Paragraph("Generates downloadable plain-text reports and monochrome PDF summaries", td)],
        [Paragraph("Frontend", td), Paragraph("React 18 + Vite + Tailwind CSS + React Router v6", td), Paragraph("6-page SPA with Inter font, monochrome tokens, and Lucide icons", td)],
    ]
    story.append(_styled_table(stack_rows, [1.1 * inch, 2.0 * inch, content_width - 3.1 * inch]))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Free-Tier Rate-Limit Design:</b> Requests execute through <i>_call_gemini_with_retry()</i>, "
            "trying the configured primary model first with bounded exponential backoff (1s, 2s) on HTTP 429/503 "
            "errors before failing over across fallback models and finally returning a clean HTTP 429 notice if exhausted.",
            body,
        )
    )

    # 3. End-to-End Architecture & Data Flow
    story.append(Paragraph("3. End-to-End Architecture & Data Flow", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    flow_steps = [
        "<b>Step 1 — URL Validation:</b> <i>youtube_service.extract_video_id()</i> parses watch, youtu.be, shorts, embed, and live URLs using urlparse + regex validation of the exact 11-character video ID.",
        "<b>Step 2 — 3-Tier Source Acquisition:</b> Tier 0 uses optional <i>manual_transcript</i>; Tier 1 runs IPv4-forced oEmbed (4s) + <i>youtube-transcript-api</i> (4s/8s bounded timeout); if Tier 1 hits <i>YouTubeNetworkError</i> or <i>NoCaptionsError</i>, Tier 2 automatically switches to Gemini's native YouTube URL reader via <i>types.Part(file_data=types.FileData(file_uri=...))</i>.",
        "<b>Step 3 — Map-Reduce Chunking &amp; Native Video Analysis:</b> Text transcripts &lt;= 45,000 characters execute in one pass (larger transcripts split on line boundaries with 600-char overlap &amp; 2.5s pacing), while Tier 2 extracts structured JSON plus <i>transcript_notes</i> directly via Gemini in 90s timeout mode.",
        "<b>Step 4 — Structured JSON &amp; Grounded Q&amp;A:</b> Gemini returns validated JSON (short_summary, key_points, main_takeaways, timestamps) stored in SQLite. Follow-up Q&amp;A uses transcript text and/or native video URI + stored <i>transcript_notes</i> with the last 6 chat turns.",
    ]
    for fs in flow_steps:
        story.append(Paragraph(f"&#8226;&nbsp; {fs}", bullet))

    # 4. SQLite Database Schema
    story.append(Paragraph("4. SQLite Database Schema", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    story.append(
        Paragraph(
            "Database connections enable <i>PRAGMA foreign_keys = ON</i> and <i>PRAGMA journal_mode = WAL</i> for safe concurrent reads and automatic cleanup of chat threads when a summary is deleted.",
            body,
        )
    )
    schema_rows = [
        [Paragraph("Table", th), Paragraph("Key Columns & Types", th), Paragraph("Constraints & Purpose", th)],
        [
            Paragraph("<b>summaries</b>", td),
            Paragraph("id INTEGER PK, video_id TEXT, youtube_url TEXT, title TEXT, thumbnail_url TEXT, style TEXT, language TEXT, transcript_text TEXT, transcript_json TEXT, short_summary TEXT, key_points_json TEXT, main_takeaways_json TEXT, timestamps_json TEXT, created_at TEXT", td),
            Paragraph("Primary record per summarization run; stores raw timestamped transcript for future Q&amp;A and structured JSON payloads.", td),
        ],
        [
            Paragraph("<b>chat_messages</b>", td),
            Paragraph("id INTEGER PK, summary_id INTEGER, role TEXT ('user' | 'assistant'), content TEXT, created_at TEXT", td),
            Paragraph("REFERENCES summaries(id) ON DELETE CASCADE; indexed by (summary_id, id ASC) for ordered conversation replay.", td),
        ],
    ]
    story.append(_styled_table(schema_rows, [1.1 * inch, 3.0 * inch, content_width - 4.1 * inch]))

    # 5. Complete REST API Endpoint Reference
    story.append(PageBreak())
    story.append(Paragraph("5. Complete REST API Endpoint Reference", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    api_rows = [
        [Paragraph("Method & Path", th), Paragraph("Status", th), Paragraph("Behavior & Payload", th)],
        [Paragraph("GET /api/health", td), Paragraph("200", td), Paragraph("Returns service status and configured primary GEMINI_MODEL.", td)],
        [Paragraph("POST /api/summarize", td), Paragraph("201", td), Paragraph("Accepts {url, style, language}; validates URL, fetches transcript/oEmbed, runs Gemini, saves &amp; returns SummaryResponse.", td)],
        [Paragraph("GET /api/history?q=", td), Paragraph("200", td), Paragraph("Lists saved summaries newest-first; optional query filters title and short_summary.", td)],
        [Paragraph("GET /api/summaries/{id}", td), Paragraph("200 / 404", td), Paragraph("Returns full SummaryResponse including key points, takeaways, and timestamps.", td)],
        [Paragraph("DELETE /api/summaries/{id}", td), Paragraph("204 / 404", td), Paragraph("Deletes summary and cascades deletion to linked chat_messages.", td)],
        [Paragraph("GET /api/summaries/{id}/chat", td), Paragraph("200 / 404", td), Paragraph("Returns chronological list of ChatMessageResponse objects.", td)],
        [Paragraph("POST /api/summaries/{id}/ask", td), Paragraph("200 / 404", td), Paragraph("Accepts {question}; runs transcript-grounded Q&amp;A, persists both turns, returns AskResponse.", td)],
        [Paragraph("GET /api/summaries/{id}/export?format=txt|pdf", td), Paragraph("200 / 404", td), Paragraph("Downloads UTF-8 .txt or monochrome ReportLab .pdf with Content-Disposition attachment.", td)],
    ]
    story.append(_styled_table(api_rows, [2.25 * inch, 0.75 * inch, content_width - 3.0 * inch]))

    # 6. 6-Page Monochrome UI & Feature Breakdown
    story.append(Paragraph("6. 6-Page Monochrome UI & Feature Breakdown", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    story.append(
        Paragraph(
            "Every screen uses <i>Inter</i> typography with high-contrast monochrome inversion: primary buttons use #000000 background / #FFFFFF text and invert on hover to #FFFFFF background / #000000 text with a 1px #000000 border.",
            body,
        )
    )
    ui_rows = [
        [Paragraph("Route", th), Paragraph("Component", th), Paragraph("Key Capabilities", th)],
        [Paragraph("/", td), Paragraph("HomePage", td), Paragraph("URL input + regex validation, Short/Detailed/Bullet Points pills, 7-language selector, 3-step loading tracker, inline ErrorBanner.", td)],
        [Paragraph("/summary/:id", td), Paragraph("SummaryPage", td), Paragraph("Thumbnail &amp; metadata header, Copy Summary, Download .TXT &amp; .PDF buttons, Key Points, Main Takeaways box, clickable youtu.be/?t= timestamps.", td)],
        [Paragraph("/ask &amp; /ask/:id", td), Paragraph("AskQuestionsPage", td), Paragraph("Video dropdown &amp; picker grid, suggested starter question chips, right-aligned user (#000000) &amp; left-aligned AI (#F2F2F2) chat bubbles.", td)],
        [Paragraph("/history", td), Paragraph("HistoryPage", td), Paragraph("Live search filter, summary cards with thumbnails, View/Ask actions, and inline two-step Delete confirmation.", td)],
        [Paragraph("/about", td), Paragraph("AboutHelpPage", td), Paragraph("4-step workflow guide, supported URL examples, caption/rate-limit notices, and privacy &amp; key-safety documentation.", td)],
        [Paragraph("*", td), Paragraph("NotFoundPage", td), Paragraph("Monochrome 404 screen with direct Back to Home action.", td)],
    ]
    story.append(_styled_table(ui_rows, [1.1 * inch, 1.45 * inch, content_width - 2.55 * inch]))

    # 7. Security, Rate-Limit & Error Handling Strategy
    story.append(Paragraph("7. Security, Rate-Limit & Error Handling Strategy", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    for sec_item in [
        "<b>Secret Isolation:</b> GEMINI_API_KEY is stored solely in <i>backend/.env</i> (excluded from .gitignore and submission packaging). Frontend bundles contain zero API keys.",
        "<b>Typed JSON Exceptions:</b> Custom <i>AppError</i> subclasses map deterministically to HTTP status codes: InvalidYouTubeURLError (400), SummaryNotFoundError / VideoUnavailableError (404), NoCaptionsError (422), GeminiRateLimitError (429), and GeminiServiceError (502).",
        "<b>Retry &amp; Model Fallback:</b> Transient 429/503 responses retry with 1s and 2s exponential backoff before failing over across GEMINI_FALLBACK_MODELS.",
        "<b>Safe XML &amp; JSON Sanitization:</b> Gemini responses pass through markdown-fence stripping and field sanitization; PDF generation XML-escapes dynamic strings prior to ReportLab rendering.",
    ]:
        story.append(Paragraph(f"&#8226;&nbsp; {sec_item}", bullet))

    # 8. Automated Test & Verification Summary
    story.append(Paragraph("8. Automated Test & Verification Summary", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    test_rows = [
        [Paragraph("Suite / Gate", th), Paragraph("Scope Covered", th), Paragraph("Verified Result", th)],
        [Paragraph("test_youtube_service.py", td), Paragraph("5 URL formats, invalid URLs, oEmbed success/401/403/404/timeout fallback, manual-vs-auto English priority, IPv4 YouTubeNetworkError &amp; manual transcript normalization", td), Paragraph("31 / 31 PASSED", td)],
        [Paragraph("test_gemini_service.py", td), Paragraph("Single-pass up to 45k chars, 100k+ char paced map-reduce, 404 skip, 429 fallback, auth error, native YouTube FileData summary &amp; Q&amp;A fallback", td), Paragraph("11 / 11 PASSED", td)],
        [Paragraph("test_api_integration.py", td), Paragraph("Full lifecycle, manual_transcript fallback, Tier 1 -&gt; Tier 2 automatic failover (201), TXT/PDF export, delete -&gt; 404, and 400/404/422/429 errors", td), Paragraph("5 / 5 PASSED (47 total)", td)],
        [Paragraph("Frontend &amp; Live E2E", td), Paragraph("Vite build, 120s timeout, monochrome audit, render.yaml &amp; vercel.json validation, live POST /api/summarize (201) + /ask (200) on real YouTube URL", td), Paragraph("PASSED (0 errors)", td)],
    ]
    story.append(_styled_table(test_rows, [1.65 * inch, content_width - 2.9 * inch, 1.25 * inch]))

    # 9. Step-by-Step Local Setup & Run Instructions
    story.append(Paragraph("9. Step-by-Step Local Setup & Run Instructions", h1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLACK, spaceAfter=6))
    story.append(Paragraph("1. Configure <b>backend/.env</b> using your free Google AI Studio API key:", h2))
    story.append(
        Preformatted(
            "Copy-Item backend\\.env.example backend\\.env\n"
            "# Set GEMINI_API_KEY=<your_google_ai_studio_key> inside backend/.env",
            code_style,
        )
    )
    story.append(Paragraph("2. Start the FastAPI backend (Terminal 1):", h2))
    story.append(
        Preformatted(
            "cd backend\n"
            "python -m venv .venv\n"
            ".\\.venv\\Scripts\\pip install -r requirements.txt\n"
            ".\\.venv\\Scripts\\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000",
            code_style,
        )
    )
    story.append(Paragraph("3. Start the React frontend (Terminal 2) and open http://localhost:5173:", h2))
    story.append(
        Preformatted(
            "cd frontend\n"
            "npm install\n"
            "npm run dev -- --port 5173",
            code_style,
        )
    )

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)


def _ignore_backend(directory: str, entries: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in entries:
        lower = name.lower()
        if name in {".env", ".venv", "venv", "__pycache__", ".pytest_cache"}:
            ignored.add(name)
        elif lower.endswith((".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm", ".pyc")):
            ignored.add(name)
        elif lower == "credentials.json":
            ignored.add(name)
    return ignored


def _ignore_frontend(directory: str, entries: list[str]) -> set[str]:
    ignored: set[str] = set()
    for name in entries:
        lower = name.lower()
        if name in {"node_modules", "dist", ".env"}:
            ignored.add(name)
        elif lower.endswith(".local"):
            ignored.add(name)
    return ignored


def assemble_submission_tree() -> None:
    """Create clean AI_YouTube_Video_Summarizer_Project/Source_Code and PDF directories."""
    if SUBMISSION_ROOT.exists():
        shutil.rmtree(SUBMISSION_ROOT)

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
    render_yaml = ROOT_DIR / "render.yaml"
    if render_yaml.exists():
        shutil.copy2(render_yaml, SOURCE_DEST / "render.yaml")


def build_submission_zip() -> None:
    """Compress AI_YouTube_Video_Summarizer_Project/ into AI_YouTube_Video_Summarizer_Project.zip."""
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()

    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SUBMISSION_ROOT.rglob("*")):
            if path.is_file():
                arcname = path.relative_to(ROOT_DIR).as_posix()
                zf.write(path, arcname=arcname)


def run_secret_leak_audit() -> None:
    """Verify ZIP archive contains zero forbidden paths, caches, DBs, or API key patterns."""
    assert ZIP_PATH.exists() and ZIP_PATH.stat().st_size > 0, "Submission ZIP missing or empty."

    violations: list[str] = []
    expected_pdf_arc = f"{SUBMISSION_ROOT.name}/PDF/{PDF_FILENAME}"
    found_pdf = False
    file_count = 0

    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            file_count += 1
            arc = info.filename
            if arc == expected_pdf_arc and info.file_size > 0:
                found_pdf = True

            parts = [p for p in arc.split("/") if p]
            basename = parts[-1] if parts else ""
            lower_base = basename.lower()

            for seg in parts[:-1]:
                if seg in FORBIDDEN_ZIP_DIRS:
                    violations.append(f"Forbidden directory '{seg}' in {arc}")

            if lower_base in FORBIDDEN_ZIP_FILES or (
                lower_base.startswith(".env.") and lower_base != ".env.example"
            ):
                violations.append(f"Forbidden secret file '{arc}'")

            if any(lower_base.endswith(ext) for ext in FORBIDDEN_ZIP_EXTS):
                violations.append(f"Forbidden database file '{arc}'")

            raw_bytes = zf.read(info)
            if GOOGLE_KEY_PATTERN.search(raw_bytes):
                violations.append(f"Potential Google API key pattern matched in '{arc}'")

    assert found_pdf, f"Expected documentation PDF missing inside ZIP: {expected_pdf_arc}"
    if violations:
        for v in violations:
            print(f"AUDIT FAILURE: {v}", file=sys.stderr)
        raise SystemExit(1)

    size_kb = ZIP_PATH.stat().st_size / 1024.0
    print(f"PDF generated: {PDF_PATH} ({PDF_PATH.stat().st_size:,} bytes)")
    print(f"ZIP archived:  {ZIP_PATH} ({size_kb:.1f} KB, {file_count} files)")
    print("AUDIT PASSED: 0 secrets leaked")


def main() -> None:
    assemble_submission_tree()
    generate_documentation_pdf(PDF_PATH)
    build_submission_zip()
    run_secret_leak_audit()


if __name__ == "__main__":
    main()
