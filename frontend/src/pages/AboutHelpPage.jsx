import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, ShieldCheck, AlertTriangle } from "lucide-react";

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Paste YouTube URL",
    detail:
      "Enter any valid YouTube link and select your desired summary style (Short, Detailed, or Bullet Points) and language.",
  },
  {
    step: "02",
    title: "Backend Transcript Fetch",
    detail:
      "The FastAPI backend extracts the 11-character video ID, reads oEmbed metadata, and retrieves captions via youtube-transcript-api without downloading any video or audio.",
  },
  {
    step: "03",
    title: "Map-Reduce Chunking",
    detail:
      "Long transcripts exceeding 14,000 characters are automatically split on line boundaries with 500-character overlap, summarized per segment (Map), and merged (Reduce).",
  },
  {
    step: "04",
    title: "Gemini Summary & Grounded Q&A",
    detail:
      "Google Gemini returns structured JSON (short summary, key points, main takeaways, clickable timestamps) saved in SQLite for export (.TXT/.PDF) and follow-up Q&A.",
  },
];

const SUPPORTED_URLS = [
  "https://www.youtube.com/watch?v=VIDEO_ID",
  "https://youtu.be/VIDEO_ID",
  "https://www.youtube.com/shorts/VIDEO_ID",
  "https://www.youtube.com/embed/VIDEO_ID",
  "https://www.youtube.com/live/VIDEO_ID",
];

export default function AboutHelpPage() {
  return (
    <div className="max-w-4xl mx-auto space-y-10">
      <section className="space-y-3 border-b border-[#D9D9D9] pb-6">
        <h1 className="text-3xl font-bold text-[#000000]">About & Help</h1>
        <p className="text-base text-[#6B6B6B] leading-relaxed">
          How the AI YouTube Video Summarizer processes captions, handles long
          videos, and keeps your API credentials safe.
        </p>
      </section>

      {/* 4-Step Workflow */}
      <section className="space-y-4">
        <h2 className="text-xl font-bold text-[#000000]">4-Step Workflow</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {WORKFLOW_STEPS.map((item) => (
            <div key={item.step} className="card-mono space-y-2">
              <div className="inline-block bg-[#000000] text-[#FFFFFF] text-xs font-mono font-semibold px-2 py-0.5">
                STEP {item.step}
              </div>
              <h3 className="text-base font-bold text-[#000000]">
                {item.title}
              </h3>
              <p className="text-sm text-[#1A1A1A] leading-relaxed">
                {item.detail}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Supported Formats */}
      <section className="space-y-3">
        <h2 className="text-xl font-bold text-[#000000]">
          Supported YouTube URL Formats
        </h2>
        <div className="card-mono space-y-2">
          {SUPPORTED_URLS.map((example) => (
            <div
              key={example}
              className="flex items-center gap-2.5 text-sm font-mono text-[#1A1A1A]"
            >
              <CheckCircle2 className="w-4 h-4 text-[#000000] shrink-0" />
              <span className="break-all">{example}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Limitations & Privacy */}
      <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="border border-[#000000] bg-[#FFFFFF] p-6 space-y-3">
          <div className="flex items-center gap-2 text-[#000000] font-bold">
            <AlertTriangle className="w-5 h-5" />
            <h2>Known Limitations</h2>
          </div>
          <ul className="space-y-2 text-sm text-[#1A1A1A] leading-relaxed list-disc pl-5">
            <li>
              Videos must have manual or auto-generated YouTube captions/subtitles
              enabled.
            </li>
            <li>
              Private, deleted, age-restricted, or unavailable videos cannot be
              summarized.
            </li>
            <li>
              Free-tier Google Gemini API rate limits apply; automatic fallback
              models and clear retry notices are built in.
            </li>
          </ul>
        </div>

        <div className="card-mono space-y-3">
          <div className="flex items-center gap-2 text-[#000000] font-bold">
            <ShieldCheck className="w-5 h-5" />
            <h2>Privacy & API Safety</h2>
          </div>
          <ul className="space-y-2 text-sm text-[#1A1A1A] leading-relaxed list-disc pl-5">
            <li>
              Zero video or audio files are ever downloaded, cached, or stored.
            </li>
            <li>
              Only transcript text and metadata are processed and saved locally
              in SQLite.
            </li>
            <li>
              Your Gemini API key stays strictly inside <code>backend/.env</code>{" "}
              and is never exposed to the browser.
            </li>
          </ul>
        </div>
      </section>

      <div className="pt-2">
        <Link to="/" className="btn-primary">
          <span>Summarize a Video</span>
          <ArrowRight className="w-4 h-4" />
        </Link>
      </div>
    </div>
  );
}
