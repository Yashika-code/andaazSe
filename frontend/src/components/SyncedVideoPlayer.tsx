"use client";

import { useEffect, useRef } from "react";

interface SyncedVideoPlayerProps {
  videoUrl: string | null;
  seekTo: number | null;
  title: string | null;
}

export function SyncedVideoPlayer({
  videoUrl,
  seekTo,
  title,
}: SyncedVideoPlayerProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    if (seekTo !== null && videoRef.current) {
      videoRef.current.currentTime = seekTo;
      videoRef.current.play().catch(() => {
        // Ignore autoplay restrictions
      });
    }
  }, [seekTo]);

  if (!videoUrl) {
    return (
      <div className="rounded-2xl border border-[#E8D9C5] bg-[#F6EDE1] aspect-video flex flex-col items-center justify-center p-6 text-center">
        <p className="font-serif font-semibold text-[#3B2314] text-lg mb-1">
          {title ?? "Cooking Video Preview"}
        </p>
        <p className="text-sm text-[#6E4E37] max-w-sm">
          Demo preview mode — no live video stream is attached. Click any
          timestamp badge to see where the synced player would seek.
        </p>
        {seekTo !== null && (
          <span className="mt-3 text-xs font-mono px-3 py-1 rounded-full bg-[#D96B27] text-white">
            Seek target: {Math.floor(seekTo / 60)}:
            {Math.floor(seekTo % 60)
              .toString()
              .padStart(2, "0")}
          </span>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-2xl overflow-hidden border border-[#E8D9C5] bg-black shadow-sm">
      <video
        ref={videoRef}
        src={videoUrl}
        controls
        className="w-full aspect-video"
      />
    </div>
  );
}

