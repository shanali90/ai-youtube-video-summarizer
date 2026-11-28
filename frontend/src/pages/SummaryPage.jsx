import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Check,
  Clock,
  Copy,
  Download,
  ExternalLink,
  FileText,
  MessageSquare,
} from "lucide-react";
import { downloadExport, getSummary } from "../api/client.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import LoadingState from "../components/LoadingState.jsx";

const STYLE_LABELS = {
  short: "Short",
  detailed: "Detailed",
  bullet_points: "Bullet Points",
};

function buildPlainTextCopy(summary) {
  const lines = [
    summary.title,
    summary.youtube_url,
    "",
    "SHORT SUMMARY",
    summary.short_summary,
    "",
    "KEY POINTS",
    ...summary.key_points.map((pt, i) => `${i + 1}. ${pt}`),
    "",
    "MAIN TAKEAWAYS",
    ...summary.main_takeaways.map((tk) => `- ${tk}`),
  ];

  if (summary.timestamps?.length) {
    lines.push(
      "",
      "KEY TIMESTAMPS",
      ...summary.timestamps.map(
        (ts) => `[${ts.time}] ${ts.label} (https://youtu.be/${summary.video_id}?t=${ts.seconds})`
      )
    );
  }
  return lines.join("\n");
}

export default function SummaryPage() {
  const { id } = useParams();
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [copied, setCopied] = useState(false);
  const [exportingFormat, setExportingFormat] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    getSummary(id)
      .then((data) => {
        if (active) {
          setSummary(data);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err?.message || "Could not load this video summary.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [id]);

  async function handleCopy() {
    if (!summary) return;
    setActionError("");
    try {
      await navigator.clipboard.writeText(buildPlainTextCopy(summary));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setActionError("Clipboard permission was denied by your browser.");
    }
  }

  async function handleExport(format) {
    if (!summary) return;
    setActionError("");
    setExportingFormat(format);
    try {
      await downloadExport(summary.id, format, `summary_${summary.video_id}`);
    } catch (err) {
      setActionError(err?.message || `Failed to download .${format.toUpperCase()} file.`);
    } finally {
      setExportingFormat("");
    }
  }

  if (loading) {
    return (
      <div className="max-w-4xl mx-auto">
        <LoadingState steps={[]} message="Loading video summary..." />
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <ErrorBanner title="Summary Unavailable" message={error || "Summary not found."} />
        <Link to="/history" className="btn-secondary">
          <ArrowLeft className="w-4 h-4" />
          <span>Back to History</span>
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-8">
      <div className="flex items-center justify-between gap-4">
        <Link
          to="/history"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-[#6B6B6B] hover:text-[#000000] transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>All Summaries</span>
        </Link>
        <span className="text-xs text-[#6B6B6B]">
          Saved {new Date(summary.created_at).toLocaleString()}
        </span>
      </div>

      {/* Video Header Card */}
      <section className="card-mono flex flex-col sm:flex-row gap-5 items-start">
        {summary.thumbnail_url ? (
          <img
            src={summary.thumbnail_url}
            alt={summary.title}
            className="w-full sm:w-56 aspect-video object-cover border border-[#D9D9D9] bg-[#FFFFFF] shrink-0"
          />
        ) : (
          <div className="w-full sm:w-56 aspect-video border border-[#D9D9D9] bg-[#FFFFFF] flex items-center justify-center shrink-0">
            <FileText className="w-8 h-8 text-[#000000]" />
          </div>
        )}
        <div className="flex-1 space-y-3 min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="bg-[#000000] text-[#FFFFFF] text-xs font-semibold px-2.5 py-0.5 uppercase tracking-wider">
              {STYLE_LABELS[summary.style] || summary.style}
            </span>
            <span className="bg-[#FFFFFF] text-[#000000] border border-[#000000] text-xs font-medium px-2.5 py-0.5">
              {summary.language}
            </span>
          </div>

          <h1 className="text-xl sm:text-2xl font-bold text-[#000000] leading-snug">
            {summary.title}
          </h1>

          <a
            href={summary.youtube_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-sm text-[#1A1A1A] underline hover:text-[#000000] break-all"
          >
            <span>Watch on YouTube</span>
            <ExternalLink className="w-3.5 h-3.5 shrink-0" />
          </a>
        </div>
      </section>

      {/* Action Bar */}
      <section className="flex flex-wrap items-center gap-3 border-b border-[#D9D9D9] pb-6">
        <button type="button" onClick={handleCopy} className="btn-secondary">
          {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
          <span>{copied ? "Copied!" : "Copy Summary"}</span>
        </button>

        <button
          type="button"
          onClick={() => handleExport("txt")}
          disabled={exportingFormat !== ""}
          className="btn-secondary"
        >
          <Download className="w-4 h-4" />
          <span>{exportingFormat === "txt" ? "Exporting..." : "Download .TXT"}</span>
        </button>

        <button
          type="button"
          onClick={() => handleExport("pdf")}
          disabled={exportingFormat !== ""}
          className="btn-secondary"
        >
          <Download className="w-4 h-4" />
          <span>{exportingFormat === "pdf" ? "Exporting..." : "Download .PDF"}</span>
        </button>

        <Link to={`/ask/${summary.id}`} className="btn-primary sm:ml-auto">
          <MessageSquare className="w-4 h-4" />
          <span>Ask Questions</span>
        </Link>
      </section>

      {actionError && (
        <ErrorBanner
          title="Export Notice"
          message={actionError}
          onDismiss={() => setActionError("")}
        />
      )}

      {/* Short Summary */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-[#000000] uppercase tracking-wide border-b border-[#D9D9D9] pb-2">
          Short Summary
        </h2>
        <p className="text-base text-[#1A1A1A] leading-relaxed whitespace-pre-line">
          {summary.short_summary}
        </p>
      </section>

      {/* Key Points */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-[#000000] uppercase tracking-wide border-b border-[#D9D9D9] pb-2">
          Key Points
        </h2>
        <ul className="space-y-2.5">
          {summary.key_points.map((point, index) => (
            <li
              key={`${index}-${point.slice(0, 16)}`}
              className="flex items-start gap-3 text-sm sm:text-base text-[#1A1A1A] leading-relaxed"
            >
              <span className="inline-flex items-center justify-center w-6 h-6 bg-[#000000] text-[#FFFFFF] text-xs font-semibold shrink-0 mt-0.5">
                {index + 1}
              </span>
              <span>{point}</span>
            </li>
          ))}
        </ul>
      </section>

      {/* Main Takeaways */}
      <section className="card-mono space-y-3">
        <h2 className="text-lg font-bold text-[#000000] uppercase tracking-wide">
          Main Takeaways
        </h2>
        <ul className="space-y-2">
          {summary.main_takeaways.map((takeaway, index) => (
            <li
              key={`${index}-${takeaway.slice(0, 16)}`}
              className="flex items-start gap-2.5 text-sm sm:text-base text-[#1A1A1A] leading-relaxed"
            >
              <span className="font-bold text-[#000000] shrink-0">—</span>
              <span>{takeaway}</span>
            </li>
          ))}
        </ul>
      </section>

      {/* Key Timestamps */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-[#000000] uppercase tracking-wide border-b border-[#D9D9D9] pb-2">
          Key Timestamps
        </h2>
        {summary.timestamps && summary.timestamps.length > 0 ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {summary.timestamps.map((ts, index) => (
              <a
                key={`${ts.seconds}-${index}`}
                href={`https://youtu.be/${summary.video_id}?t=${ts.seconds}`}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center justify-between gap-3 p-3.5 bg-[#FFFFFF] border border-[#D9D9D9] hover:border-[#000000] hover:bg-[#F2F2F2] transition-colors group"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span className="inline-flex items-center gap-1 bg-[#000000] text-[#FFFFFF] text-xs font-mono font-semibold px-2 py-1 shrink-0">
                    <Clock className="w-3 h-3" />
                    {ts.time}
                  </span>
                  <span className="text-sm text-[#1A1A1A] font-medium truncate">
                    {ts.label}
                  </span>
                </div>
                <ExternalLink className="w-4 h-4 text-[#6B6B6B] group-hover:text-[#000000] shrink-0" />
              </a>
            ))}
          </div>
        ) : (
          <p className="text-sm text-[#6B6B6B]">
            No timestamps were extracted for this video.
          </p>
        )}
      </section>
    </div>
  );
}
