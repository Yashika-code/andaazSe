
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { listRecipes } from "@/lib/api";
import type { JobStatus, RecipeSummary } from "@/types/recipe";

const STATUS_BADGE: Record<JobStatus, string> = {
  COMPLETED: "bg-emerald-50 text-emerald-800 border-emerald-200",
  PROCESSING: "bg-amber-50 text-amber-800 border-amber-200",
  PENDING_UPLOAD: "bg-stone-100 text-stone-700 border-stone-300",
  FAILED: "bg-rose-50 text-rose-800 border-rose-200",
};

export default function DashboardPage() {
  const [recipes, setRecipes] = useState<RecipeSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    listRecipes()
      .then((data) => {
        if (active) {
          setRecipes(data.recipes ?? []);
          setError("");
        }
      })
      .catch(() => {
        if (active) {
          setError("Unable to load recipes. Please try again.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-8 animate-fade-in">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-bold text-[#3B2314]">
            Recipe Dashboard
          </h1>
          <p className="text-sm text-[#6E4E37] mt-1">
            Track video processing status and open your structured recipes.
          </p>
        </div>

        <Link
          href="/upload"
          className="px-5 py-2.5 rounded-xl bg-[#D96B27] text-white text-sm font-semibold hover:bg-[#B85316] transition-colors shadow-sm"
        >
          + Upload New Video
        </Link>
      </div>

      {loading ? (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {[1, 2].map((n) => (
            <div
              key={n}
              className="h-40 rounded-2xl border border-[#E8D9C5] bg-white/60 animate-pulse"
            />
          ))}
        </div>
      ) : error ? (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-4 text-sm text-rose-800">
          {error}
        </div>
      ) : recipes.length === 0 ? (
        <div className="rounded-2xl border border-[#E8D9C5] bg-white p-10 text-center">
          <h2 className="font-serif text-xl font-bold text-[#3B2314]">
            No recipes yet
          </h2>
          <p className="text-sm text-[#6E4E37] mt-2">
            Upload a cooking video to generate your first traditional recipe.
          </p>
          <Link
            href="/upload"
            className="inline-block mt-5 px-5 py-2.5 rounded-xl bg-[#D96B27] text-white text-sm font-semibold hover:bg-[#B85316]"
          >
            Upload Video
          </Link>
        </div>
      ) : (
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {recipes.map((recipe) => (
            <Link
              key={recipe.recipe_id}
              href={`/recipes/${recipe.recipe_id}`}
              className="group rounded-2xl border border-[#E8D9C5] bg-white p-6 shadow-sm hover:border-[#D96B27] transition-all flex flex-col justify-between gap-4"
            >
              <div className="space-y-2">
                <span
                  className={`text-xs font-semibold px-2.5 py-0.5 rounded-full border ${
                    STATUS_BADGE[recipe.status]
                  }`}
                >
                  {recipe.status}
                </span>

                <h2 className="font-serif text-xl font-bold text-[#3B2314] group-hover:text-[#D96B27] transition-colors">
                  {recipe.title ?? "Untitled Recipe"}
                </h2>
              </div>

              <div className="flex items-center justify-between text-xs text-[#6E4E37] pt-3 border-t border-[#F6EDE1]">
                <span>
                  {recipe.language_detected
                    ? `Language: ${recipe.language_detected}`
                    : "Language: Pending"}
                </span>
                <span className="font-medium text-[#D96B27]">
                  View Details &rarr;
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

