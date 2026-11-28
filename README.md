# AI YouTube Video Summarizer

A full-stack, strictly monochrome (**#000000 – #FFFFFF – #F2F2F2**) web application that validates YouTube URLs, retrieves official captions/subtitles on the backend without downloading video or audio files, summarizes short and long videos via **Google Gemini** (`google-genai` SDK with single-pass up to 45k chars and paced map-reduce chunking above), persists summaries and Q&A threads in **SQLite**, and exports clean `.TXT` and monochrome `.PDF` reports. Includes a direct **Manual Transcript Fallback** if YouTube blocks datacenter/ISP connections.

## Architecture Overview

- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLite (`sqlite3` with WAL mode and cascade foreign keys), `youtube-transcript-api` v1.x (with IPv4 adapter & bounded connect/read timeouts), `google-genai` SDK (45s/90s timeouts, auto-skip on 404/400, fallback across `gemini-3.5-flash-lite` → `gemini-3.8-flash` → `gemini-3.6-flash` → `gemini-2.5-flash` → `gemini-2.0-flash`), and `reportlab` + `uharfbuzz` + `python-bidi` with bundled Noto fonts for Latin, Hindi (Devanagari), Urdu, and Arabic PDF generation.
- **Frontend (`frontend/`)**: React 18, Vite, React Router v6, Tailwind CSS, Lucide icons, `Inter` typography, 120-second `AbortController` timeout, and strict monochrome palette (`#000000`, `#FFFFFF`, `#1A1A1A`, `#6B6B6B`, `#D9D9D9`, `#F2F2F2`).

## 6-Page Frontend Route Map

| Route | Page | Purpose |
| --- | --- | --- |
| `/` | `HomePage` | Paste YouTube URL (or expand **Or paste transcript text directly**), choose style (`Short`, `Detailed`, `Bullet Points`) and language, track step-by-step progress |
| `/summary/:id` | `SummaryPage` | View video header, Copy Summary, Download `.TXT` / `.PDF`, key points, main takeaways, and clickable `youtu.be/{id}?t={sec}` timestamps |
| `/ask` & `/ask/:id` | `AskQuestionsPage` | Select a saved video, use suggested starter chips, and ask follow-up questions grounded strictly in the transcript |
| `/history` | `HistoryPage` | Search saved summaries, jump to summary/Q&A views, or delete records with confirmation |
| `/about` | `AboutHelpPage` | Explains the 4-step pipeline, supported URL formats, caption/rate-limit constraints, and privacy protections |
| `*` | `NotFoundPage` | Monochrome 404 fallback page with link back to Home |

## Local `.env` Setup & Running (Windows PowerShell)

1. Obtain a free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/docs/models).
2. Copy the example environment file:

```powershell
Copy-Item backend\.env.example backend\.env
```

3. Edit `backend/.env` and insert your key:

```ini
GEMINI_API_KEY=your_free_google_ai_studio_key
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_FALLBACK_MODELS=gemini-3.8-flash,gemini-3.6-flash,gemini-2.5-flash,gemini-2.0-flash
DATABASE_URL=sqlite:///./summarizer.db
FRONTEND_ORIGIN=http://localhost:5173
```

4. Start the Backend (Terminal 1):

```powershell
cd backend
.\.venv\Scripts\uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

5. Start the Frontend (Terminal 2):

```powershell
cd frontend
npm install
npm run dev -- --port 5173
```

Open `http://localhost:5173` in your browser.

---

## 100% Free Cloud Deployment Guide (Render + Vercel + cron-job.org)

### Step 1: Push Repository to GitHub
Make sure `.gitignore` excludes `backend/.env`, `*.db`, `.venv/`, and `node_modules/`. Commit and push your repo to GitHub.

### Step 2: Deploy Back-End on Render Free Tier
1. Log into [Render](https://render.com) → **New +** → **Web Service** (or **Blueprint** using `render.yaml` in the repo root).
2. Configure:
   - **Root Directory**: `backend`
   - **Runtime**: `Python 3`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type**: `Free`
   - **Health Check Path**: `/api/health`
3. Add Environment Variables:
   - `GEMINI_API_KEY` = your Google AI Studio key
   - `GEMINI_MODEL` = `gemini-3.5-flash-lite`
   - `GEMINI_FALLBACK_MODELS` = `gemini-3.8-flash,gemini-3.6-flash,gemini-2.5-flash`
   - `FRONTEND_ORIGINS` = `https://ai-youtube-video-summarizer-two.vercel.app/`
4. Live Render URL: `https://ai-youtube-video-summarizer-l66p.onrender.com` — verify `/api/health` returns `{"status":"ok",...,"api_key_configured":true}`.

### Step 3: Deploy Front-End on Vercel Free Tier (or Render Static Site)
1. Log into [Vercel](https://vercel.com) → **Add New Project** → import the same GitHub repository.
2. Set **Root Directory** to `frontend` (`frontend/vercel.json` automatically configures SPA rewrites for all 6 routes).
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://ai-youtube-video-summarizer-l66p.onrender.com` (your Render Back-End URL, no trailing slash).
4. Click **Deploy**, then copy your Vercel URL (`https://ai-youtube-video-summarizer-two.vercel.app/`) into `FRONTEND_ORIGINS` on Render (optional, since `*.vercel.app` and `*.onrender.com` regex CORS is also pre-enabled).

*(Alternative)*: Deploying via `render.yaml` Blueprint automatically creates both `yt-summarizer-api` and the `yt-summarizer-web` Render Static Site with `/* -> /index.html` rewrites.

### Step 4: Keep Render Awake with cron-job.org (Free)
Render Free Web Services spin down after 15 minutes of inactivity. Prevent cold starts:
1. Create a free account at [cron-job.org](https://cron-job.org).
2. Create a cron job hitting `https://ai-youtube-video-summarizer-l66p.onrender.com/api/health` every **10 minutes** (`*/10 * * * *`).

---

## Automated Tests & Submission Packaging

```powershell
# Run full backend unit + integration test suite
.\backend\.venv\Scripts\pytest backend\tests -v

# Build production frontend bundle
cd frontend; npm run build; cd ..

# Generate monochrome Project Documentation PDF, build submission folder/ZIP, and run secret-leak audit
.\backend\.venv\Scripts\python package_submission.py
```
