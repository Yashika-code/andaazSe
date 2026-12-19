import type { ConflictFlag } from "@/types/recipe";
import { formatTimestamp } from "./IngredientList";

interface ConflictAlertBannerProps {
  conflicts: ConflictFlag[];
  onSeek?: (timestamp: number) => void;
}

export function ConflictAlertBanner({
  conflicts,
  onSeek,
}: ConflictAlertBannerProps) {
  if (conflicts.length === 0) return null;

  return (
    <div className="rounded-2xl border border-amber-300 bg-amber-50/90 p-5 shadow-sm">
      <div className="flex items-center gap-2 mb-2">
        <span className="text-amber-800 font-bold text-sm uppercase tracking-wide">
          Audio / Video Conflict Detected ({conflicts.length})
        </span>
      </div>
      <p className="text-sm text-amber-900 mb-3">
        Our pipeline flagged differences between what was spoken and what was
        visually observed. Please review these moments in the video:
      </p>
      <ul className="space-y-2.5">
        {conflicts.map((conflict, idx) => (
          <li
            key={idx}
            className="rounded-xl bg-white/80 border border-amber-200 p-3 text-sm text-[#3B2314]"
          >
            <div className="flex items-center justify-between gap-2 mb-1">
              <span className="font-semibold">{conflict.description}</span>
              <button
                type="button"
                onClick={() => onSeek?.(conflict.timestamp)}
                className="text-xs font-mono px-2 py-0.5 rounded bg-amber-100 text-amber-900 hover:bg-[#D96B27] hover:text-white transition-colors"
              >
                @{formatTimestamp(conflict.timestamp)}
              </button>
            </div>
            <p className="text-xs text-[#6E4E37]">
              <strong>Audio:</strong> {conflict.audio_claim} &bull;{" "}
              <strong>Video:</strong> {conflict.video_observation}
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}

