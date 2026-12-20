import logging
import os
import subprocess
from dataclasses import dataclass
import shutil

logger = logging.getLogger(__name__)


@dataclass
class ExtractedFrame:
    timestamp: float
    image_bytes: bytes
    image_format: str = "jpeg"


class VideoFrameExtractor:
    """Extracts video frames at configurable intervals while preserving timestamps."""

    def __init__(self, interval_seconds: float = 5.0, max_frames: int = 30) -> None:
        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be positive.")
        if max_frames <= 0:
            raise ValueError("max_frames must be positive.")
        self.interval_seconds = interval_seconds
        self.max_frames = max_frames

    def extract_frames(self, video_path: str, output_dir: str) -> list[ExtractedFrame]:
        """Extract frames using ffmpeg at `interval_seconds` and return timestamped bytes."""
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        os.makedirs(output_dir, exist_ok=True)
        pattern = os.path.join(output_dir, "frame_%04d.jpg")
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            video_path,
            "-vf",
            f"fps=1/{self.interval_seconds}",
            "-frames:v",
            str(self.max_frames),
            pattern,
        ]
        try:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        except FileNotFoundError as exc:
            raise RuntimeError("ffmpeg is not installed or not on PATH.") from exc
        except subprocess.CalledProcessError as exc:
            logger.exception("ffmpeg frame extraction failed")
            raise RuntimeError(f"Frame extraction failed: {exc.stderr}") from exc

        frames: list[ExtractedFrame] = []
        files = sorted(f for f in os.listdir(output_dir) if f.endswith(".jpg"))
        for idx, filename in enumerate(files):
            full_path = os.path.join(output_dir, filename)
            with open(full_path, "rb") as fh:
                frames.append(
                    ExtractedFrame(
                        timestamp=round(idx * self.interval_seconds, 2),
                        image_bytes=fh.read(),
                        image_format="jpeg",
                    )
                )
        return frames

    
    def extract_audio(self, video_path: str, output_path: str) -> str:
        """Extract mono 16kHz WAV audio from a video using FFmpeg."""

        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")

        ffmpeg_path = shutil.which("ffmpeg")
        if not ffmpeg_path:
            raise RuntimeError("FFmpeg executable not found in PATH.")

        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        command = [
            ffmpeg_path,
            "-y",
            "-i", video_path,
            "-vn",
            "-ac", "1",
            "-ar", "16000",
            "-c:a", "pcm_s16le",
            output_path,
        ]

        try:
            result = subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
                timeout=300,
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("FFmpeg audio extraction timed out.") from exc
        except subprocess.CalledProcessError as exc:
            error_detail = (exc.stderr or exc.stdout or str(exc))[-3000:]
            logger.error("FFmpeg audio extraction failed: %s", error_detail)
            raise RuntimeError(
                f"Could not extract audio from video: {error_detail}"
            ) from exc

        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            raise RuntimeError("Extracted audio file is empty.")

        logger.info("Audio extracted successfully: %s", output_path)
        return output_path