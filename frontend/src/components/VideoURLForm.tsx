
"use client";

import { useState, type FormEvent } from "react";
import { createRecipeFromURL } from "@/lib/api";

export function VideoURLForm() {
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();

    setError(null);
    setStatusMessage(null);

    const trimmedUrl = url.trim();

    if (!trimmedUrl) {
      setError("Please enter a video URL.");
      return;
    }

    try {
      const parsedUrl = new URL(trimmedUrl);

      if (!["http:", "https:"].includes(parsedUrl.protocol)) {
        setError("Please enter a valid HTTP or HTTPS URL.");
        return;
      }
    } catch {
      setError("Please enter a valid video URL.");
      return;
    }

    setIsProcessing(true);
    setStatusMessage("Downloading and validating your video...");

    try {
      const result = await createRecipeFromURL(trimmedUrl);

      setStatusMessage(
        `Video accepted! Recipe ID: ${result.recipe_id}. Track processing on your Dashboard.`
      );
      setUrl("");
    } catch (err) {
      const message =
        err instanceof Error
          ? err.message
          : "Could not process the video URL.";

      setError(message);
      setStatusMessage(null);
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-[#E8D9C5] bg-white p-6 sm:p-8 shadow-sm space-y-5"
    >
      <div className="space-y-2">
        <h2 className="font-serif text-xl font-semibold text-[#3B2314]">
          Generate Recipe from Video Link
        </h2>

        <p className="text-sm text-[#6E4E37]">
          Paste a direct link to an MP4 cooking video. Our AI will analyze
          the video and generate a step-by-step recipe.
        </p>
      </div>

      <div className="space-y-2">
        <label
          htmlFor="video-url"
          className="block text-sm font-medium text-[#3B2314]"
        >
          Video URL
        </label>

        <input
          id="video-url"
          type="url"
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            setError(null);
            setStatusMessage(null);
          }}
          placeholder="https://example.com/cooking-video.mp4"
          maxLength={2048}
          disabled={isProcessing}
          className="w-full rounded-xl border border-[#E8D9C5] px-4 py-3 text-sm text-[#3B2314] outline-none focus:border-[#D96B27] focus:ring-2 focus:ring-[#D96B27]/10 disabled:opacity-50"
        />
      </div>

      <button
        type="submit"
        disabled={isProcessing || !url.trim()}
        className="w-full sm:w-auto px-6 py-3 rounded-xl bg-[#D96B27] text-white text-sm font-semibold hover:bg-[#B85316] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
      >
        {isProcessing ? "Processing..." : "Generate Recipe from Link"}
      </button>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {statusMessage && (
        <div className="rounded-xl border border-[#E8D9C5] bg-[#F6EDE1] px-4 py-3 text-sm text-[#3B2314]">
          {statusMessage}
        </div>
      )}

      <p className="text-xs text-[#8B735F]">
        Currently supports direct MP4 video links only. YouTube and Instagram
        links are not supported.
      </p>
    </form>
  );
}
