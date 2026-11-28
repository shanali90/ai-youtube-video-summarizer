import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ExternalLink,
  FileText,
  MessageSquare,
  Search,
  Trash2,
} from "lucide-react";
import { deleteSummary, getHistory } from "../api/client.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import LoadingState from "../components/LoadingState.jsx";

export default function HistoryPage() {
  const [items, setItems] = useState([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  async function loadHistory(searchText = "") {
    setLoading(true);
    setError("");
    try {
      const data = await getHistory(searchText);
      setItems(data);
    } catch (err) {
      setError(err?.message || "Failed to load summary history.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadHistory("");
  }, []);

  const filteredItems = items.filter((item) => {
    const q = query.trim().toLowerCase();
    if (!q) return true;
    return (
      item.title.toLowerCase().includes(q) ||
      item.short_summary.toLowerCase().includes(q)
    );
  });

  async function handleDelete(id) {
    setDeletingId(id);
    setError("");
    try {
      await deleteSummary(id);
      setItems((prev) => prev.filter((item) => item.id !== id));
      setConfirmDeleteId(null);
    } catch (err) {
      setError(err?.message || "Failed to delete summary.");
    } finally {
      setDeletingId(null);
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 border-b border-[#D9D9D9] pb-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-[#000000]">Summary History</h1>
          <p className="text-sm text-[#6B6B6B]">
            Browse, search, revisit, or delete previously summarized YouTube videos.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-[#6B6B6B] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter by title or summary..."
            aria-label="Filter saved summaries"
            className="input-mono pl-10 py-2"
          />
        </div>
      </div>

      {error && (
        <ErrorBanner
          title="History Error"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {loading && <LoadingState steps={[]} message="Loading saved summaries..." />}

      {!loading && items.length === 0 && (
        <div className="card-mono text-center py-12 space-y-4">
          <FileText className="w-8 h-8 text-[#000000] mx-auto" />
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-[#000000]">
              No summaries saved yet
            </h2>
            <p className="text-sm text-[#6B6B6B]">
              Summarize your first YouTube video to see it stored here.
            </p>
          </div>
          <Link to="/" className="btn-primary">
            Back to Home
          </Link>
        </div>
      )}

      {!loading && items.length > 0 && filteredItems.length === 0 && (
        <div className="card-mono text-center py-10 space-y-3">
          <p className="text-sm text-[#1A1A1A]">
            No saved summaries match &ldquo;{query}&rdquo;.
          </p>
          <button
            type="button"
            onClick={() => setQuery("")}
            className="btn-secondary text-xs py-1.5 px-3"
          >
            Clear Filter
          </button>
        </div>
      )}

      {!loading && filteredItems.length > 0 && (
        <div className="space-y-4">
          {filteredItems.map((item) => {
            const isConfirming = confirmDeleteId === item.id;
            const isDeleting = deletingId === item.id;

            return (
              <article
                key={item.id}
                className="card-mono p-5 flex flex-col sm:flex-row gap-5"
              >
                {item.thumbnail_url ? (
                  <img
                    src={item.thumbnail_url}
                    alt={item.title}
                    className="w-full sm:w-48 aspect-video object-cover border border-[#D9D9D9] bg-[#FFFFFF] shrink-0"
                  />
                ) : (
                  <div className="w-full sm:w-48 aspect-video border border-[#D9D9D9] bg-[#FFFFFF] flex items-center justify-center shrink-0">
                    <FileText className="w-7 h-7 text-[#000000]" />
                  </div>
                )}

                <div className="flex-1 min-w-0 flex flex-col justify-between gap-4">
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs">
                      <span className="bg-[#000000] text-[#FFFFFF] px-2 py-0.5 font-semibold uppercase tracking-wider">
                        {item.style}
                      </span>
                      <span className="bg-[#FFFFFF] text-[#000000] border border-[#000000] px-2 py-0.5 font-medium">
                        {item.language}
                      </span>
                      <span className="text-[#6B6B6B]">
                        {new Date(item.created_at).toLocaleDateString(undefined, {
                          year: "numeric",
                          month: "short",
                          day: "numeric",
                        })}
                      </span>
                    </div>

                    <h2 className="text-lg font-bold text-[#000000] leading-snug">
                      {item.title}
                    </h2>

                    <p className="text-sm text-[#1A1A1A] line-clamp-2 leading-relaxed">
                      {item.short_summary}
                    </p>

                    <a
                      href={item.youtube_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-[#6B6B6B] hover:text-[#000000] underline"
                    >
                      <span>Original YouTube Link</span>
                      <ExternalLink className="w-3 h-3" />
                    </a>
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5 pt-1">
                    <Link
                      to={`/summary/${item.id}`}
                      className="btn-primary text-xs py-2 px-3.5"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      <span>View Summary</span>
                    </Link>

                    <Link
                      to={`/ask/${item.id}`}
                      className="btn-secondary text-xs py-2 px-3.5"
                    >
                      <MessageSquare className="w-3.5 h-3.5" />
                      <span>Ask Questions</span>
                    </Link>

                    {!isConfirming ? (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(item.id)}
                        className="btn-secondary text-xs py-2 px-3 sm:ml-auto"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        <span>Delete</span>
                      </button>
                    ) : (
                      <div className="flex items-center gap-2 sm:ml-auto">
                        <button
                          type="button"
                          disabled={isDeleting}
                          onClick={() => handleDelete(item.id)}
                          className="btn-primary text-xs py-2 px-3"
                        >
                          {isDeleting ? "Deleting..." : "Confirm Delete"}
                        </button>
                        <button
                          type="button"
                          disabled={isDeleting}
                          onClick={() => setConfirmDeleteId(null)}
                          className="btn-secondary text-xs py-2 px-3"
                        >
                          Cancel
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
