import Link from "next/link";
import { DEMO_RECIPES } from "@/lib/demo-data";
import { SourceBadge } from "@/components/SourceBadge";

const HOW_IT_WORKS = [
  {
    step: "01",
    title: "Upload Home Cooking Video",
    description:
      "Record your family's traditional recipe in Hindi, Hinglish, or English and upload it directly.",
  },
  {
    step: "02",
    title: "Audio & Visual Extraction",
    description:
      "Amazon Transcribe captures spoken instructions while multimodal analysis observes colour, texture, and consistency changes.",
  },
  {
    step: "03",
    title: "Aligned, Honest Recipe",
    description:
      "Strands Agents align timestamps, preserve traditional cues like 'thoda sa', and flag any uncertainties or conflicts.",
  },
];

export default function LandingPage() {
  const sampleRecipe = DEMO_RECIPES["demo-gajar-halwa"];

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12 space-y-20">
      {/* Hero Section */}
      <section className="text-center max-w-3xl mx-auto space-y-6 animate-fade-in">
        <span className="inline-block px-3.5 py-1 rounded-full bg-[#F6EDE1] border border-[#E8D9C5] text-xs font-semibold uppercase tracking-wider text-[#D96B27]">
          Traditional Kitchen Wisdom, Structured
        </span>
        <h1 className="font-serif text-4xl sm:text-5xl font-bold text-[#3B2314] leading-tight">
          Turn your grandmother&apos;s{" "}
          <span className="text-[#D96B27]">andaaz se</span> cooking into
          beginner-friendly recipes.
        </h1>
        <p className="text-lg text-[#6E4E37] leading-relaxed">
          Andaaz Se converts home-cooking videos narrated in Hindi or Hinglish
          into timestamped, step-by-step recipes—preserving authentic sensory
          cues without fabricating measurements.
        </p>
        <div className="flex flex-wrap items-center justify-center gap-4 pt-2">
          <Link
            href="/upload"
            className="px-6 py-3.5 rounded-xl bg-[#D96B27] text-white font-semibold shadow-sm hover:bg-[#B85316] transition-colors"
          >
            Upload Your Cooking Video
          </Link>
          <Link
            href="/recipes/demo-gajar-halwa"
            className="px-6 py-3.5 rounded-xl bg-white border border-[#E8D9C5] text-[#3B2314] font-semibold hover:bg-[#F6EDE1] transition-colors"
          >
            View Example Recipe
          </Link>
        </div>
      </section>

      {/* How It Works */}
      <section className="space-y-8">
        <div className="text-center">
          <h2 className="font-serif text-3xl font-bold text-[#3B2314]">
            How It Works
          </h2>
          <p className="text-[#6E4E37] mt-2">
            From natural kitchen narration to traceable, beginner-safe steps.
          </p>
        </div>
        <div className="grid md:grid-cols-3 gap-6">
          {HOW_IT_WORKS.map((item) => (
            <div
              key={item.step}
              className="rounded-2xl border border-[#E8D9C5] bg-white p-6 shadow-sm space-y-3"
            >
              <span className="inline-block font-mono text-sm font-bold text-[#D96B27] bg-[#F6EDE1] px-2.5 py-1 rounded-lg">
                Step {item.step}
              </span>
              <h3 className="font-serif text-xl font-bold text-[#3B2314]">
                {item.title}
              </h3>
              <p className="text-sm text-[#6E4E37] leading-relaxed">
                {item.description}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Example Recipe Preview */}
      <section className="rounded-3xl border border-[#E8D9C5] bg-[#F6EDE1]/70 p-6 sm:p-10 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="text-xs font-semibold uppercase tracking-wider text-[#D96B27]">
              Static Demo Preview (Not AI-Generated Live)
            </span>
            <h2 className="font-serif text-2xl sm:text-3xl font-bold text-[#3B2314] mt-1">
              {sampleRecipe.title}
            </h2>
          </div>
          <Link
            href="/recipes/demo-gajar-halwa"
            className="px-4 py-2 rounded-xl bg-[#D96B27] text-white text-sm font-semibold hover:bg-[#B85316] transition-colors"
          >
            Open Full Recipe &rarr;
          </Link>
        </div>

        <div className="grid md:grid-cols-2 gap-6">
          <div className="rounded-2xl bg-white border border-[#E8D9C5] p-5 space-y-3">
            <h3 className="font-semibold text-[#3B2314]">
              Sample Preserved Ingredients
            </h3>
            <ul className="space-y-2 text-sm">
              {sampleRecipe.ingredients.slice(0, 3).map((ing, i) => (
                <li
                  key={i}
                  className="flex items-center justify-between gap-2 border-b border-[#F6EDE1] pb-2 last:border-0 last:pb-0"
                >
                  <span>
                    <strong>{ing.name}</strong> — {ing.quantity ?? "null"}
                  </span>
                  <SourceBadge source={ing.source_type} />
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl bg-white border border-[#E8D9C5] p-5 space-y-3">
            <h3 className="font-semibold text-[#3B2314]">
              Sample Step with Sensory Cue
            </h3>
            <p className="text-sm text-[#3B2314]">
              {sampleRecipe.steps[0].instruction}
            </p>
            <div className="rounded-xl bg-[#FDF8F2] border border-[#E8D9C5] p-3 text-xs text-[#6E4E37]">
              <strong className="text-[#D96B27] uppercase mr-1.5">
                {sampleRecipe.steps[0].traditional_cues[0].cue_type} cue:
              </strong>
              {sampleRecipe.steps[0].traditional_cues[0].description}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
