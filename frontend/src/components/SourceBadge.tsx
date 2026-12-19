import type { SourceType } from "@/types/recipe";

const SOURCE_STYLES: Record<
  SourceType,
  { label: string; className: string; title: string }
> = {
  stated: {
    label: "Stated in Audio",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
    title: "Explicitly spoken in the video audio",
  },
  observed: {
    label: "Observed in Video",
    className: "bg-amber-50 text-amber-800 border-amber-200",
    title: "Visually observed in extracted video frames",
  },
  inferred: {
    label: "AI Inferred",
    className: "bg-stone-100 text-stone-700 border-stone-300",
    title: "Inferred from context; verify before cooking",
  },
};

export function SourceBadge({ source }: { source: SourceType }) {
  const style = SOURCE_STYLES[source];
  return (
    <span
      title={style.title}
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${style.className}`}
    >
      {style.label}
    </span>
  );
}

export function UncertainBadge() {
  return (
    <span
      title="This detail could not be determined with certainty"
      className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border bg-rose-50 text-rose-700 border-rose-200"
    >
      Uncertain
    </span>
  );
}

