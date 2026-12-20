
import json
import logging
import re
import time
from typing import Any

from google import genai
from google.genai import types
from pydantic import ValidationError

from app.config import Settings
from app.services.bedrock_service import VisualObservation

logger = logging.getLogger(__name__)

MAX_RETRIES = 3

VISUAL_SYSTEM_PROMPT = """
You are a visual cooking observer for Andaaz Se.

Describe ONLY what is clearly visible in the provided cooking video frame.

STRICT RULES:
1. Never claim to observe something that is not clearly visible.
2. Never infer exact quantities such as grams, ml or spoons.
3. Never assume a gesture represents a specific measurement.
4. If an action or state change is unclear, set uncertain=true.
5. Return valid JSON only, with these fields:
{
  "observable_action": "string or null",
  "visual_changes": ["string"],
  "confidence": 0.0,
  "uncertain": false
}
"""


class GeminiVisualService:
    """Analyze cooking video frames using Gemini vision."""

    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is not configured.")

        self.client = genai.Client(
            api_key=settings.gemini_api_key
        )
        self.model_id = settings.gemini_reasoning_model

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
        message = str(exc)

        match = re.search(
            r"retry in ([0-9.]+)s",
            message,
            re.IGNORECASE,
        )

        if match:
            return float(match.group(1)) + 1.0

        return min(5 * (2 ** attempt), 30)

    def analyze_frame(
        self,
        timestamp: float,
        image_bytes: bytes,
        image_format: str = "jpeg",
    ) -> VisualObservation:

        mime_type = {
            "jpeg": "image/jpeg",
            "jpg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp",
        }.get(image_format.lower())

        if not mime_type:
            raise ValueError(
                f"Unsupported image format: {image_format}"
            )

        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model_id,
                    contents=[
                        VISUAL_SYSTEM_PROMPT,
                        f"Analyze this cooking frame at timestamp {timestamp} seconds.",
                        types.Part.from_bytes(
                            data=image_bytes,
                            mime_type=mime_type,
                        ),
                    ],
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        response_mime_type="application/json",
                    ),
                )

                raw_text = response.text

                if not raw_text:
                    raise RuntimeError(
                        "Gemini returned an empty visual response."
                    )

                parsed: dict[str, Any] = json.loads(raw_text)
                parsed["timestamp"] = timestamp

                return VisualObservation.model_validate(parsed)

            except Exception as exc:
                if (
                    self._is_rate_limit_error(exc)
                    and attempt < MAX_RETRIES
                ):
                    delay = self._retry_delay(exc, attempt)

                    logger.warning(
                        "Gemini rate limit hit at timestamp=%s. "
                        "Retrying in %.1f seconds (%s/%s).",
                        timestamp,
                        delay,
                        attempt + 1,
                        MAX_RETRIES,
                    )

                    time.sleep(delay)
                    continue

                logger.exception(
                    "Gemini visual analysis failed at timestamp=%s",
                    timestamp,
                )
                raise

        raise RuntimeError("Gemini visual analysis exhausted all retries.")
