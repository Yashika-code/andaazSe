import type { RecipeStep } from "@/types/recipe";
import { SourceBadge, UncertainBadge } from "./SourceBadge";
import { formatTimestamp } from "./IngredientList";

interface RecipeStepCardProps {
  step: RecipeStep;
  onSeek?: (timestamp: number) => void;
}

export function RecipeStepCard({ step, onSeek }: RecipeStepCardProps) {
  return (
    <div className="rounded-2xl border border-[#E8D9C5] bg-white p-6 shadow-sm hover:border-[#D96B27]/50 transition-colors">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2.5">
          <span className="w-8 h-8 rounded-full bg-[#D96B27] text-white font-bold text-sm flex items-center justify-center">
            {step.step_number}
          </span>
          <button
            type="button"
            onClick={() => onSeek?.(step.start_time)}
            className="text-xs font-medium px-2.5 py-1 rounded-lg bg-[#F6EDE1] text-[#6E4E37] hover:bg-[#D96B27] hover:text-white transition-colors"
          >
            {formatTimestamp(step.start_time)} – {formatTimestamp(step.end_time)}
          </button>
        </div>

        <div className="flex items-center gap-1.5">
          <SourceBadge source={step.source_type} />
          {step.uncertain && <UncertainBadge />}
        </div>
      </div>

      <p className="text-[#3B2314] text-base leading-relaxed mb-4">
        {step.instruction}
      </p>

      {step.traditional_cues.length > 0 && (
        <div className="mb-4 space-y-2">
          {step.traditional_cues.map((cue, idx) => (
            <div
              key={idx}
              className="rounded-xl bg-[#FDF8F2] border border-[#E8D9C5] px-4 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
            >
              <div className="text-sm">
                <span className="font-semibold uppercase tracking-wide text-xs text-[#D96B27] mr-2">
                  {cue.cue_type} cue:
                </span>
                <span className="text-[#3B2314]">{cue.description}</span>
              </div>
              <SourceBadge source={cue.source_type} />
            </div>
          ))}
        </div>
      )}

      {step.evidence.length > 0 && (
        <div className="pt-3 border-t border-[#F6EDE1] space-y-1.5">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#6E4E37]">
            Source Evidence
          </p>
          {step.evidence.map((ev, idx) => (
            <div
              key={idx}
              className="text-xs text-[#6E4E37] flex items-start gap-2"
            >
              <button
                type="button"
                onClick={() => onSeek?.(ev.timestamp)}
                className="shrink-0 font-mono px-1.5 py-0.5 rounded bg-[#F6EDE1] hover:bg-[#D96B27] hover:text-white transition-colors"
              >
                {ev.type === "audio" ? "Audio" : "Video"} @
                {formatTimestamp(ev.timestamp)}
              </button>
              <span className="italic">&ldquo;{ev.excerpt}&rdquo;</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

