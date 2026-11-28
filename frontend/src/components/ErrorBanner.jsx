import { AlertCircle, X } from "lucide-react";

export default function ErrorBanner({ message, title = "Notice", onDismiss }) {
  if (!message) return null;

  return (
    <div
      role="alert"
      className="bg-[#F2F2F2] border border-[#000000] border-l-4 p-4 flex items-start justify-between gap-3 text-[#1A1A1A]"
    >
      <div className="flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-[#000000] shrink-0 mt-0.5" />
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="inline-block bg-[#000000] text-[#FFFFFF] text-[11px] font-semibold uppercase tracking-wider px-2 py-0.5">
              {title}
            </span>
          </div>
          <p className="text-sm leading-relaxed text-[#1A1A1A]">{message}</p>
        </div>
      </div>

      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss error"
          className="p-1 text-[#6B6B6B] hover:text-[#000000] transition-colors shrink-0"
        >
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
}
