import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, FileText, MessageSquare, Send } from "lucide-react";
import {
  askQuestion,
  getChatMessages,
  getHistory,
  getSummary,
} from "../api/client.js";
import ErrorBanner from "../components/ErrorBanner.jsx";
import LoadingState from "../components/LoadingState.jsx";

const STARTER_QUESTIONS = [
  "What is the main argument?",
  "List any tools or resources mentioned",
  "What are the step-by-step recommendations?",
  "What conclusion does the speaker reach?",
];

export default function AskQuestionsPage() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [historyList, setHistoryList] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [selectedSummary, setSelectedSummary] = useState(null);
  const [messages, setMessages] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [question, setQuestion] = useState("");
  const [error, setError] = useState("");

  const messagesEndRef = useRef(null);

  useEffect(() => {
    let active = true;
    setHistoryLoading(true);
    getHistory()
      .then((items) => {
        if (active) setHistoryList(items);
      })
      .catch((err) => {
        if (active) setError(err?.message || "Failed to load saved videos.");
      })
      .finally(() => {
        if (active) setHistoryLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!id) {
      setSelectedSummary(null);
      setMessages([]);
      return;
    }

    let active = true;
    setChatLoading(true);
    setError("");

    Promise.all([getSummary(id), getChatMessages(id)])
      .then(([summaryData, chatData]) => {
        if (active) {
          setSelectedSummary(summaryData);
          setMessages(chatData);
        }
      })
      .catch((err) => {
        if (active) {
          setSelectedSummary(null);
          setError(err?.message || "Could not load conversation for this video.");
        }
      })
      .finally(() => {
        if (active) setChatLoading(false);
      });

    return () => {
      active = false;
    };
  }, [id]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  async function submitQuestion(textToAsk) {
    const cleaned = textToAsk.trim();
    if (!id || cleaned.length < 2 || sending) return;

    setError("");
    setSending(true);
    try {
      const response = await askQuestion(id, cleaned);
      setMessages((prev) => [
        ...prev,
        response.user_message,
        response.assistant_message,
      ]);
      setQuestion("");
    } catch (err) {
      setError(
        err?.message || "Failed to get an answer. Please try again."
      );
    } finally {
      setSending(false);
    }
  }

  function handleFormSubmit(event) {
    event.preventDefault();
    if (question.trim().length < 2) {
      setError("Please enter a question with at least 2 characters.");
      return;
    }
    submitQuestion(question);
  }

  function handleSelectVideo(event) {
    const nextId = event.target.value;
    if (nextId) {
      navigate(`/ask/${nextId}`);
    } else {
      navigate("/ask");
    }
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#D9D9D9] pb-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-[#000000]">
            Ask Questions About Video
          </h1>
          <p className="text-sm text-[#6B6B6B]">
            Answers are grounded strictly in the saved video transcript.
          </p>
        </div>

        {historyList.length > 0 && (
          <div className="w-full sm:w-72">
            <label htmlFor="video-selector" className="sr-only">
              Select a summarized video
            </label>
            <select
              id="video-selector"
              value={id || ""}
              onChange={handleSelectVideo}
              className="input-mono py-2"
            >
              <option value="">Choose a summarized video...</option>
              {historyList.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.title}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && (
        <ErrorBanner
          title="Q&A Notice"
          message={error}
          onDismiss={() => setError("")}
        />
      )}

      {historyLoading && (
        <LoadingState steps={[]} message="Loading summarized videos..." />
      )}

      {!historyLoading && historyList.length === 0 && !id && (
        <div className="card-mono text-center py-12 space-y-4">
          <MessageSquare className="w-8 h-8 text-[#000000] mx-auto" />
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-[#000000]">
              No summarized videos yet
            </h2>
            <p className="text-sm text-[#6B6B6B]">
              Summarize a YouTube video first, then ask follow-up questions here.
            </p>
          </div>
          <Link to="/" className="btn-primary">
            Summarize a Video
          </Link>
        </div>
      )}

      {!historyLoading && historyList.length > 0 && !id && (
        <div className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-[#6B6B6B]">
            Or pick a recent video below
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {historyList.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => navigate(`/ask/${item.id}`)}
                className="text-left card-mono p-4 hover:border-[#000000] transition-colors flex items-start gap-3"
              >
                {item.thumbnail_url ? (
                  <img
                    src={item.thumbnail_url}
                    alt={item.title}
                    className="w-24 aspect-video object-cover border border-[#D9D9D9] shrink-0"
                  />
                ) : (
                  <div className="w-24 aspect-video border border-[#D9D9D9] bg-[#FFFFFF] flex items-center justify-center shrink-0">
                    <FileText className="w-5 h-5 text-[#000000]" />
                  </div>
                )}
                <div className="min-w-0 space-y-1">
                  <div className="text-sm font-semibold text-[#000000] line-clamp-2">
                    {item.title}
                  </div>
                  <div className="text-xs text-[#6B6B6B]">
                    {item.language} • {item.style}
                  </div>
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {id && chatLoading && (
        <LoadingState steps={[]} message="Loading transcript Q&A thread..." />
      )}

      {id && !chatLoading && selectedSummary && (
        <div className="space-y-5">
          {/* Selected video banner */}
          <div className="card-mono p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              {selectedSummary.thumbnail_url ? (
                <img
                  src={selectedSummary.thumbnail_url}
                  alt={selectedSummary.title}
                  className="w-20 aspect-video object-cover border border-[#D9D9D9] shrink-0"
                />
              ) : (
                <div className="w-20 aspect-video border border-[#D9D9D9] bg-[#FFFFFF] flex items-center justify-center shrink-0">
                  <FileText className="w-5 h-5 text-[#000000]" />
                </div>
              )}
              <div className="min-w-0">
                <h2 className="text-sm sm:text-base font-semibold text-[#000000] truncate">
                  {selectedSummary.title}
                </h2>
                <p className="text-xs text-[#6B6B6B]">
                  Style: {selectedSummary.style} | Language:{" "}
                  {selectedSummary.language}
                </p>
              </div>
            </div>
            <Link
              to={`/summary/${selectedSummary.id}`}
              className="btn-secondary text-xs py-1.5 px-3 shrink-0"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>View Summary</span>
            </Link>
          </div>

          {/* Suggested starter chips */}
          <div className="space-y-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#6B6B6B]">
              Suggested Questions
            </span>
            <div className="flex flex-wrap gap-2">
              {STARTER_QUESTIONS.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  disabled={sending}
                  onClick={() => submitQuestion(chip)}
                  className="text-xs px-3 py-1.5 bg-[#FFFFFF] text-[#1A1A1A] border border-[#D9D9D9] hover:border-[#000000] hover:bg-[#000000] hover:text-[#FFFFFF] transition-colors disabled:opacity-50"
                >
                  {chip}
                </button>
              ))}
            </div>
          </div>

          {/* Chat Thread */}
          <div className="border border-[#D9D9D9] bg-[#FFFFFF] p-4 sm:p-6 space-y-4 min-h-[280px] max-h-[480px] overflow-y-auto">
            {messages.length === 0 ? (
              <div className="text-center py-12 text-sm text-[#6B6B6B]">
                No questions asked yet. Click a starter prompt above or ask your
                own question below.
              </div>
            ) : (
              messages.map((msg) => {
                const isUser = msg.role === "user";
                return (
                  <div
                    key={msg.id}
                    className={`flex ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    <div
                      className={`max-w-[85%] px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                        isUser
                          ? "bg-[#000000] text-[#FFFFFF]"
                          : "bg-[#F2F2F2] text-[#1A1A1A] border border-[#D9D9D9]"
                      }`}
                    >
                      <div
                        className={`text-[10px] font-semibold uppercase tracking-wider mb-1 ${
                          isUser ? "text-[#D9D9D9]" : "text-[#6B6B6B]"
                        }`}
                      >
                        {isUser ? "You" : "Gemini Assistant"}
                      </div>
                      {msg.content}
                    </div>
                  </div>
                );
              })
            )}

            {sending && (
              <div className="flex justify-start">
                <div className="bg-[#F2F2F2] border border-[#D9D9D9] px-4 py-3 text-sm text-[#6B6B6B]">
                  Searching transcript and generating answer...
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input Box */}
          <form onSubmit={handleFormSubmit} className="flex gap-3">
            <label htmlFor="ask-input" className="sr-only">
              Ask a follow-up question
            </label>
            <input
              id="ask-input"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask anything covered in this video..."
              disabled={sending}
              maxLength={1000}
              className="input-mono flex-1"
            />
            <button
              type="submit"
              disabled={sending || question.trim().length < 2}
              className="btn-primary shrink-0"
            >
              <Send className="w-4 h-4" />
              <span>{sending ? "Sending..." : "Send"}</span>
            </button>
          </form>
        </div>
      )}
    </div>
  );
}
