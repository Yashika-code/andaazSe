import json
import logging
from typing import Any
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from pydantic import BaseModel, Field, ValidationError
from app.config import Settings

logger = logging.getLogger(__name__)

VISUAL_SYSTEM_PROMPT = """You are a visual cooking observer for "Andaaz Se".
Describe ONLY what is clearly visible in the provided cooking video frame.

STRICT RULES:
1. Never claim to observe something that is not clearly visible.
2. Never infer exact quantities (grams, ml, spoons) from visual appearance.
3. Never assume a gesture represents a specific measurement.
4. If an action or state change is unclear, set uncertain=true.
5. Return ONLY valid JSON matching:
{
  "observable_action": "string or null",
  "visual_changes": ["string"],
  "confidence": 0.0 to 1.0,
  "uncertain": true/false
}"""


class VisualObservation(BaseModel):
    timestamp: float = Field(..., ge=0)
    observable_action: str | None = None
    visual_changes: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    uncertain: bool = False


class BedrockVisualService:
    """Analyzes extracted cooking frames using an available Amazon Bedrock multimodal model."""

    def __init__(
        self,
        settings: Settings,
        model_id: str = "anthropic.claude-3-5-sonnet-20241022-v2:0",
    ) -> None:
        self.settings = settings
        self.model_id = model_id
        self._bedrock = None
        self._runtime = None

    @property
    def bedrock_client(self):
        if self._bedrock is None:
            self._bedrock = boto3.client("bedrock", region_name=self.settings.aws_region)
        return self._bedrock

    @property
    def runtime_client(self):
        if self._runtime is None:
            self._runtime = boto3.client(
                "bedrock-runtime", region_name=self.settings.aws_region
            )
        return self._runtime

    def verify_model_available(self) -> bool:
        """Verify that the configured multimodal model is available in the target region."""
        try:
            resp = self.bedrock_client.list_foundation_models(byOutputModality="TEXT")
            models = resp.get("modelSummaries", [])
            return any(
                m.get("modelId") == self.model_id
                and "IMAGE" in m.get("inputModalities", [])
                for m in models
            )
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to verify Bedrock model availability")
            raise RuntimeError(f"Bedrock model verification failed: {exc}") from exc

    def analyze_frame(
        self,
        timestamp: float,
        image_bytes: bytes,
        image_format: str = "jpeg",
    ) -> VisualObservation:
        """Send a single frame to Bedrock Converse API and return a validated VisualObservation."""
        try:
            resp = self.runtime_client.converse(
                modelId=self.model_id,
                system=[{"text": VISUAL_SYSTEM_PROMPT}],
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "image": {
                                    "format": image_format,
                                    "source": {"bytes": image_bytes},
                                }
                            },
                            {
                                "text": f"Analyze this cooking frame at timestamp {timestamp}s."
                            },
                        ],
                    }
                ],
                inferenceConfig={"temperature": 0.0, "maxTokens": 300},
            )
            raw_text = resp["output"]["message"]["content"][0]["text"]
            parsed = json.loads(raw_text)
            parsed["timestamp"] = timestamp
            return VisualObservation.model_validate(parsed)
        except (BotoCoreError, ClientError, json.JSONDecodeError, ValidationError, KeyError) as exc:
            logger.exception("Bedrock visual analysis failed at timestamp=%s", timestamp)
            raise RuntimeError(f"Visual analysis failed: {exc}") from exc

