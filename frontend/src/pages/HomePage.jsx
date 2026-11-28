import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  ChevronDown,
  ChevronUp,
  FileText,
  Link2,
  Sparkles,
} from "lucide-react";
import { summarizeVideo } from "../api/client.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import LoadingState from "../components/LoadingState.jsx";

const STYLES = [
  { id: "short", label: "Short", hint: "3–4 sentences + concise points" },
  { id: "detailed", label: "Detailed", hint: "Multi-paragraph deep overview" },
  { id: "bullet_points", label: "Bullet Points", hint: "Crisp scannable breakdown" },
];

const LANGUAGES = [
  "English",
  "Hindi",
  "Urdu",
  "Spanish",
  "French",
  "Arabic",
  "German",
];

const YOUTUBE_URL_PATTERN =
  /^(https?:\/\/)?(www\.|m\.|music\.)?(youtube\.com\/(watch\?.*v=[A-Za-z0-9_-]{11}|shorts\/[A-Za-z0-9_-]{11}|embed\/[A-Za-z0-9_-]{11}|live\/[A-Za-z0-9_-]{11})|youtu\.be\/[A-Za-z0-9_-]{11})/i;

export default function HomePage() {
  const navigate = useNavigate();
  const [url, setUrl] = useState("");
  const [style, setStyle] = useState("short");
  const [language, setLanguage] = useState("English");
  const [showManualInput, setShowManualInput] = useState(false);
  const [manualTranscript, setManualTranscript] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeStep, setActiveStep] = useState(0);
  const [error, setError] = useState("");
  const timersRef = useRef([]);

  useEffect(() => {
    return () => {
      timersRef.current.forEach(clearTimeout);
    };
  }, []);

  function clearStepTimers() {
    timersRef.current.forEach(clearTimeout);
    timersRef.current = [];
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    const trimmedUrl = url.trim();
    const trimmedTranscript = manualTranscript.trim();

    if (!trimmedUrl && !trimmedTranscript) {
      setError(
        "Please paste a YouTube video URL or enter transcript text directly."
      );
      return;
    }

    if (trimmedUrl && !YOUTUBE_URL_PATTERN.test(trimmedUrl)) {
      setError(
        "Please enter a valid YouTube URL (youtube.com/watch?v=..., youtu.be/..., shorts/, embed/, or live/)."
      );
      return;
    }

    setLoading(true);
    setActiveStep(0);
    clearStepTimers();

    timersRef.current.push(setTimeout(() => setActiveStep(1), 650));
    timersRef.current.push(setTimeout(() => setActiveStep(2), 1600));

    try {
      const result = await summarizeVideo({
        url: trimmedUrl,
        style,
        language,
        manual_transcript: trimmedTranscript,
      });
      navigate(`/summary/${result.id}`);
    } catch (err) {
      setError(
        err?.message || "Something went wrong while summarizing this video."
      );
    } finally {
      clearStepTimers();
      setLoading(false);
    }
  }

  const loadingSteps = manualTranscript.trim()
    ? [
        "Validating input",
        "Formatting pasted transcript",
        "Reading video & generating summary with Gemini...",
      ]
    : [
        "Validating URL",
        "Checking captions or video stream",
        "Reading video & generating summary with Gemini...",
      ];

  return (
    <div className="max-w-3xl mx-auto space-y-10">
      <section className="space-y-4 pt-2">
        <div className="inline-flex items-center gap-2 border border-[#000000] px-3 py-1 text-xs font-semibold uppercase tracking-wider text-[#000000]">
          <Sparkles className="w-3.5 h-3.5" />
          <span>Transcript-Grounded AI Summaries</span>
        </div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight text-[#000000]">
          Distill any YouTube video into clear notes and grounded answers.
        </h1>
        <p className="text-base text-[#6B6B6B] leading-relaxed max-w-2xl">
          Paste a YouTube link to extract its captions, summarize long talks with
          single-pass or map-reduce chunking, export monochrome reports, and ask
          follow-up questions backed directly by the transcript.
        </p>
      </section>

      <section className="card-mono space-y-6">
        <form onSubmit={handleSubmit} className="space-y-6" noValidate>
          <div className="space-y-2">
            <label
              htmlFor="youtube-url"
              className="block text-sm font-semibold text-[#000000]"
            >
              YouTube Video URL
            </label>
            <div className="relative">
              <Link2 className="w-4 h-4 text-[#6B6B6B] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="youtube-url"
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=..."
                disabled={loading}
                className="input-mono pl-10"
                autoComplete="off"
              />
            </div>
            <p className="text-xs text-[#6B6B6B]">
              Supports standard watch URLs, <code>youtu.be</code> short links,
              Shorts, Embeds, and Live replays with captions enabled.
            </p>
          </div>

          <div className="space-y-2">
            <span className="block text-sm font-semibold text-[#000000]">
              Summary Style
            </span>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {STYLES.map((option) => {
                const isSelected = style === option.id;
                return (
                  <button
                    key={option.id}
                    type="button"
                    disabled={loading}
                    onClick={() => setStyle(option.id)}
                    aria-pressed={isSelected}
                    className={`text-left p-3.5 border transition-colors ${
                      isSelected
                        ? "bg-[#000000] text-[#FFFFFF] border-[#000000]"
                        : "bg-[#FFFFFF] text-[#1A1A1A] border-[#D9D9D9] hover:border-[#000000]"
                    }`}
                  >
                    <div className="text-sm font-semibold">{option.label}</div>
                    <div
                      className={`text-xs mt-1 ${
                        isSelected ? "text-[#D9D9D9]" : "text-[#6B6B6B]"
                      }`}
                    >
                      {option.hint}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 items-end">
            <div className="space-y-2">
              <label
                htmlFor="summary-language"
                className="block text-sm font-semibold text-[#000000]"
              >
                Output Language
              </label>
              <select
                id="summary-language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                disabled={loading}
                className="input-mono py-2.5"
              >
                {LANGUAGES.map((lang) => (
                  <option key={lang} value={lang}>
                    {lang}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="btn-primary w-full py-3"
            >
              <span>{loading ? "Summarizing..." : "Summarize Video"}</span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>

          {/* Cloud IP-Block Insurance: Direct Transcript Fallback */}
          <div className="border-t border-[#D9D9D9] pt-4 space-y-3">
            <button
              type="button"
              disabled={loading}
              onClick={() => setShowManualInput((prev) => !prev)}
              aria-expanded={showManualInput}
              className="inline-flex items-center gap-2 text-xs font-semibold text-[#000000] hover:underline"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>Or paste transcript text directly</span>
              {showManualInput ? (
                <ChevronUp className="w-3.5 h-3.5" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5" />
              )}
            </button>

            {showManualInput && (
              <div className="space-y-2 bg-[#FFFFFF] border border-[#D9D9D9] p-4">
                <label
                  htmlFor="manual-transcript"
                  className="block text-xs font-semibold text-[#000000]"
                >
                  Manual Transcript Fallback (Optional)
                </label>
                <textarea
                  id="manual-transcript"
                  rows={5}
                  value={manualTranscript}
                  onChange={(e) => setManualTranscript(e.target.value)}
                  disabled={loading}
                  placeholder="Paste video transcript lines here (e.g. [01:15] Architecture overview...). Useful if YouTube blocks cloud/datacenter IPs."
                  className="input-mono resize-y text-xs leading-relaxed"
                />
                <p className="text-[11px] text-[#6B6B6B]">
                  When filled, the backend skips YouTube transcript scraping and
                  sends your pasted text straight to Gemini (keeping the YouTube
                  URL above if provided).
                </p>
              </div>
            )}
          </div>
        </form>

        {loading && (
          <LoadingState
            steps={loadingSteps}
            activeStep={activeStep}
            message="Reading video & generating summary with Gemini..."
          />
        )}

        {error && (
          <ErrorBanner
            title="Unable to Summarize"
            message={error}
            onDismiss={() => setError("")}
          />
        )}
      </section>

      <section className="grid grid-cols-1 sm:grid-cols-3 gap-4 border-t border-[#D9D9D9] pt-8">
        <div className="space-y-1">
          <h2 className="text-sm font-semibold text-[#000000]">
            No Video Downloads
          </h2>
          <p className="text-xs text-[#6B6B6B] leading-relaxed">
            Reads official captions via transcript extraction without storing any
            video or audio files.
          </p>
        </div>
        <div className="space-y-1">
          <h2 className="text-sm font-semibold text-[#000000]">
            Clickable Timestamps
          </h2>
          <p className="text-xs text-[#6B6B6B] leading-relaxed">
            Jump straight to exact moments on YouTube and export clean .TXT or
            monochrome .PDF reports.
          </p>
        </div>
        <div className="space-y-1">
          <h2 className="text-sm font-semibold text-[#000000]">
            Saved History & Q&A
          </h2>
          <p className="text-xs text-[#6B6B6B] leading-relaxed">
            Revisit previous videos in{" "}
            <Link to="/history" className="underline text-[#000000]">
              History
            </Link>{" "}
            or ask follow-up questions anytime.
          </p>
        </div>
      </section>
    </div>
  );
}
