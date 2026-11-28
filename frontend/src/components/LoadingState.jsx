import { Check, Loader2 } from "lucide-react";

const DEFAULT_STEPS = [
  "Validating URL",
  "Fetching transcript",
  "Generating summary with Gemini...",
];

export default function LoadingState({
  steps = DEFAULT_STEPS,
  activeStep = 0,
  message = "",
}) {
  if (message && (!steps || steps.length === 0)) {
    return (
      <div className="card-mono flex items-center gap-3 text-sm text-[#1A1A1A]">
        <Loader2 className="w-4 h-4 animate-spin text-[#000000] shrink-0" />
        <span>{message}</span>
      </div>
    );
  }

  return (
    <div
      className="card-mono space-y-4"
      role="status"
      aria-live="polite"
    >
      <div className="flex items-center gap-2.5 text-sm font-semibold text-[#000000]">
        <Loader2 className="w-4 h-4 animate-spin shrink-0" />
        <span>{message || "Processing YouTube video..."}</span>
      </div>

      <ol className="space-y-2.5">
        {steps.map((step, index) => {
          const isComplete = index < activeStep;
          const isCurrent = index === activeStep;
          return (
            <li
              key={step}
              className={`flex items-center gap-3 text-sm ${
                isCurrent
                  ? "text-[#000000] font-semibold"
                  : isComplete
                  ? "text-[#1A1A1A]"
                  : "text-[#6B6B6B]"
              }`}
            >
              <span
                className={`w-5 h-5 flex items-center justify-center border text-xs shrink-0 ${
                  isComplete
                    ? "bg-[#000000] text-[#FFFFFF] border-[#000000]"
                    : isCurrent
                    ? "bg-[#FFFFFF] text-[#000000] border-[#000000]"
                    : "bg-[#FFFFFF] text-[#6B6B6B] border-[#D9D9D9]"
                }`}
              >
                {isComplete ? <Check className="w-3 h-3" /> : index + 1}
              </span>
              <span>{step}</span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
