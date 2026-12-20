
import logging
import re
import time
from typing import Any

from google import genai
from google.genai import types

from app.config import Settings

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


class GeminiTranscriptionService:
    """Transcribes prerecorded audio using Gemini word-level timestamps."""

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is not configured.")

        self.client = genai.Client(
            api_key=settings.gemini_api_key,
            http_options=types.HttpOptions(api_version="v1beta"),
        )
        self.model_id = settings.gemini_transcription_model

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> bool:
        return (
            getattr(exc, "code", None) == 429
            or getattr(exc, "status_code", None) == 429
            or "429" in str(exc)
            or "RESOURCE_EXHAUSTED" in str(exc)
        )

    @staticmethod
    def _retry_delay(exc: Exception, attempt: int) -> float:
        match = re.search(
            r"retry in ([0-9.]+)s",
            str(exc),
            re.IGNORECASE,
        )
        if match:
            return float(match.group(1)) + 1.0

        return min(5 * (2 ** attempt), 30)

    def transcribe_audio(self, audio_path: str) -> list[dict[str, Any]]:
        uploaded_file = self.client.files.upload(file=audio_path)

        try:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    interaction = self.client.interactions.create(
                        model=self.model_id,
                        input=[
                            {
                                "type": "audio",
                                "uri": uploaded_file.uri,
                                "mime_type": uploaded_file.mime_type,
                            }
                        ],
                        generation_config={
                            "transcription_config": {
                                "mode": {
                                    "type": "verbatim",
                                    "timestamp_granularities": ["word"],
                                }
                            }
                        },
                    )

                    if getattr(interaction, "status", None) != "completed":
                        raise RuntimeError(
                            f"Gemini transcription status: "
                            f"{getattr(interaction, 'status', 'unknown')}"
                        )

                    words = self._extract_words(interaction)
                    return self._group_words(words)

                except Exception as exc:
                    if (
                        self._is_rate_limit_error(exc)
                        and attempt < MAX_RETRIES
                    ):
                        delay = self._retry_delay(exc, attempt)

                        logger.warning(
                            "Gemini transcription rate limit hit. "
                            "Retrying in %.1f seconds (%s/%s).",
                            delay,
                            attempt + 1,
                            MAX_RETRIES,
                        )
                        time.sleep(delay)
                        continue

                    logger.exception("Gemini transcription failed.")
                    raise

        finally:
            try:
                self.client.files.delete(name=uploaded_file.name)
            except Exception:
                logger.warning("Temporary Gemini audio cleanup failed.")

    @staticmethod
    def _seconds(value: Any) -> float:
        if hasattr(value, "total_seconds"):
            return float(value.total_seconds())

        text = str(value).strip()
        if text.endswith("s"):
            return float(text[:-1])

        return float(text)

    @classmethod
    def _extract_words(cls, interaction: Any) -> list[dict[str, Any]]:
        words = []

        for step in getattr(interaction, "steps", []) or []:
            for content in getattr(step, "content", []) or []:
                for annotation in getattr(content, "annotations", []) or []:
                    if getattr(annotation, "type", None) != "word_info":
                        continue

                    start = getattr(annotation, "start_offset", None)
                    end = getattr(annotation, "end_offset", None)
                    word = getattr(annotation, "text", "")

                    if start is None or end is None or not word:
                        continue

                    words.append({
                        "word": word,
                        "start_time": cls._seconds(start),
                        "end_time": cls._seconds(end),
                    })

        if not words:
            raise RuntimeError(
                "Gemini returned no word-level timestamp annotations."
            )

        return words

    @staticmethod
    def _group_words(
        words: list[dict[str, Any]],
        max_duration: float = 8.0,
    ) -> list[dict[str, Any]]:
        segments = []
        current = []
        start = None

        for word in words:
            if start is None:
                start = word["start_time"]

            current.append(word)
            elapsed = word["end_time"] - start
            text = word["word"]

            if elapsed >= max_duration or text.endswith(
                (".", "?", "!", "।")
            ):
                segments.append({
                    "start_time": start,
                    "end_time": word["end_time"],
                    "text": " ".join(item["word"] for item in current),
                    "confidence": None,
                })
                current = []
                start = None

        if current:
            segments.append({
                "start_time": start,
                "end_time": current[-1]["end_time"],
                "text": " ".join(item["word"] for item in current),
                "confidence": None,
            })

        return segments
