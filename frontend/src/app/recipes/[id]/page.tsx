"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { getRecipe } from "@/lib/api";
import { DEMO_RECIPES } from "@/lib/demo-data";
import type { Recipe } from "@/types/recipe";
import { SyncedVideoPlayer } from "@/components/SyncedVideoPlayer";
import { IngredientList } from "@/components/IngredientList";
import { RecipeStepCard } from "@/components/RecipeStepCard";
import { ConflictAlertBanner } from "@/components/ConflictAlertBanner";

function RecipeDetailsContent() {
  const params = useParams<{ id: string }>();
  const recipeId = params?.id ?? "";

  const [recipe, setRecipe] = useState<Recipe | null>(
    DEMO_RECIPES[recipeId] ?? null
  );
  const [loading, setLoading] = useState(!DEMO_RECIPES[recipeId]);
  const [error, setError] = useState<string | null>(null);
  const [seekTo, setSeekTo] = useState<number | null>(null);

  useEffect(() => {
    if (!recipeId || DEMO_RECIPES[recipeId]) return;

    let active = true;
    getRecipe(recipeId)
      .then((data) => {
        if (active) setRecipe(data);
      })
      .catch((err) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Could not load recipe."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [recipeId]);

  if (loading) {
    return (
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
        <div className="h-64 rounded-2xl bg-white/70 border border-[#E8D9C5] animate-pulse" />
      </div>
    );
  }

  if (error || !recipe) {
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12 text-center space-y-4">
        <h1 className="font-serif text-2xl font-bold text-[#3B2314]">
          Recipe Not Found
        </h1>
        <p className="text-sm text-[#6E4E37]">
          {error ?? "No recipe matched this ID."}
        </p>
        <Link
          href="/dashboard"
          className="inline-block px-5 py-2.5 rounded-xl bg-[#D96B27] text-white text-sm font-semibold"
        >
          Back to Dashboard
        </Link>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-10 space-y-8 animate-fade-in">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex items-center gap-2">
            <Link
              href="/dashboard"
              className="text-xs font-medium text-[#6E4E37] hover:text-[#D96B27]"
            >
              &larr; Dashboard
            </Link>
            {recipe.is_demo && (
              <span className="text-xs px-2.5 py-0.5 rounded-full bg-[#F6EDE1] border border-[#E8D9C5] text-[#6E4E37] font-medium">
                Static Demo Data
              </span>
            )}
          </div>
          <h1 className="font-serif text-3xl sm:text-4xl font-bold text-[#3B2314]">
            {recipe.title ?? "Untitled Recipe"}
          </h1>
          <p className="text-sm text-[#6E4E37]">
            Status: <strong>{recipe.status}</strong> &bull; Language:{" "}
            <strong>{recipe.language_detected ?? "Undetermined"}</strong>
            {recipe.prep_time && (
              <>
                {" "}
                &bull; Prep: <strong>{recipe.prep_time}</strong>
              </>
            )}
            {recipe.cook_time && (
              <>
                {" "}
                &bull; Cook: <strong>{recipe.cook_time}</strong>
              </>
            )}
          </p>
          {recipe.introduction && (
            <p className="text-sm text-[#3B2314] max-w-2xl pt-1">
              {recipe.introduction}
            </p>
          )}
        </div>
      </div>

      {/* Uncertain Fields Notice */}
      {recipe.uncertain_fields.length > 0 && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50/80 px-5 py-3.5 text-sm text-rose-900">
          <strong>Uncertain / Undetermined Fields:</strong>{" "}
          {recipe.uncertain_fields.join(", ")}. These were not fabricated
          because they were not clearly stated or visible.
        </div>
      )}

      {/* Conflicts */}
      <ConflictAlertBanner
        conflicts={recipe.conflicts}
        onSeek={(ts) => setSeekTo(ts)}
      />

      {/* Main Content Grid */}
      <div className="grid lg:grid-cols-12 gap-8 items-start">
        <div className="lg:col-span-5 space-y-6 lg:sticky lg:top-24">
          <SyncedVideoPlayer
            videoUrl={recipe.video_url}
            seekTo={seekTo}
            title={recipe.title}
          />
          <IngredientList
            ingredients={recipe.ingredients}
            onSeek={(ts) => setSeekTo(ts)}
          />
        </div>

        <div className="lg:col-span-7 space-y-4">
          <h2 className="font-serif text-2xl font-bold text-[#3B2314]">
            Step-by-Step Instructions
          </h2>
          {recipe.steps.length === 0 ? (
            <div className="rounded-2xl border border-[#E8D9C5] bg-white p-6 text-sm text-[#6E4E37]">
              Steps are not available yet (current status: {recipe.status}).
            </div>
          ) : (
            recipe.steps.map((step) => (
              <RecipeStepCard
                key={step.step_number}
                step={step}
                onSeek={(ts) => setSeekTo(ts)}
              />
            ))
          )}

          {recipe.traditional_tips && recipe.traditional_tips.length > 0 && (
            <div className="rounded-2xl border border-[#E8D9C5] bg-[#F6EDE1]/70 p-6 space-y-2">
              <h3 className="font-serif text-lg font-bold text-[#3B2314]">
                Traditional Tips
              </h3>
              <ul className="list-disc list-inside text-sm text-[#3B2314] space-y-1">
                {recipe.traditional_tips.map((tip, idx) => (
                  <li key={idx}>{tip}</li>
                ))}
              </ul>
            </div>
          )}

          {recipe.clarification_questions &&
            recipe.clarification_questions.length > 0 && (
              <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-6 space-y-2">
                <h3 className="font-serif text-lg font-bold text-amber-900">
                  Clarification Questions
                </h3>
                <ul className="list-disc list-inside text-sm text-amber-900 space-y-1">
                  {recipe.clarification_questions.map((q, idx) => (
                    <li key={idx}>{q}</li>
                  ))}
                </ul>
              </div>
            )}
        </div>
      </div>
    </div>
  );
}

export default function RecipeDetailsPage() {
  return (
    <Suspense
      fallback={
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12">
          <div className="h-64 rounded-2xl bg-white/70 border border-[#E8D9C5] animate-pulse" />
        </div>
      }
    >
      <RecipeDetailsContent />
    </Suspense>
  );
}

