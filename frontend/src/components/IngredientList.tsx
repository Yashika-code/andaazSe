import type { Ingredient } from "@/types/recipe";
import { SourceBadge, UncertainBadge } from "./SourceBadge";

interface IngredientListProps {
  ingredients: Ingredient[];
  onSeek?: (timestamp: number) => void;
}

export function formatTimestamp(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function IngredientList({ ingredients, onSeek }: IngredientListProps) {
  if (ingredients.length === 0) {
    return (
      <div className="rounded-2xl border border-[#E8D9C5] bg-white p-6 text-sm text-[#6E4E37]">
        No ingredients extracted yet.
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-[#E8D9C5] bg-white p-6 shadow-sm">
      <h2 className="font-serif text-xl font-bold text-[#3B2314] mb-4">
        Ingredients
      </h2>
      <ul className="divide-y divide-[#F6EDE1]">
        {ingredients.map((item, idx) => (
          <li
            key={`${item.name}-${idx}`}
            className="py-3.5 first:pt-0 last:pb-0 flex flex-col gap-2"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="font-semibold text-[#3B2314]">{item.name}</p>
                <p className="text-sm text-[#6E4E37] mt-0.5">
                  {item.quantity ? (
                    <>
                      {item.quantity}
                      {item.is_vague && (
                        <span className="ml-2 text-xs italic text-[#8B6B52]">
                          (traditional / non-exact measure)
                        </span>
                      )}
                    </>
                  ) : (
                    <span className="italic text-rose-700">
                      Quantity not specified (null)
                    </span>
                  )}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                <SourceBadge source={item.source_type} />
                {item.uncertain && <UncertainBadge />}
              </div>
            </div>

            {item.evidence_timestamps.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {item.evidence_timestamps.map((ts) => (
                  <button
                    key={ts}
                    type="button"
                    onClick={() => onSeek?.(ts)}
                    className="text-xs px-2 py-0.5 rounded-md bg-[#F6EDE1] text-[#6E4E37] hover:bg-[#D96B27] hover:text-white transition-colors"
                  >
                    @{formatTimestamp(ts)}
                  </button>
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

