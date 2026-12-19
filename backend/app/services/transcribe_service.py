import json
import logging
from typing import Any
from urllib.parse import urlparse
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from app.config import Settings

logger = logging.getLogger(__name__)


class TranscribeService:
    """Manages asynchronous Amazon Transcribe jobs and parses timestamped results."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None
        self._s3_client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client(
                "transcribe", region_name=self.settings.aws_region
            )
        return self._client

    @property
    def s3_client(self):
        if self._s3_client is None:
            self._s3_client = boto3.client("s3", region_name=self.settings.aws_region)
        return self._s3_client

    def start_transcription_job(
        self,
        recipe_id: str,
        s3_key: str,
        language_code: str = "hi-IN",
    ) -> dict[str, str]:
        """Start an asynchronous Amazon Transcribe job for the uploaded video."""
        job_name = f"andaaz-se-{recipe_id}"
        media_uri = f"s3://{self.settings.s3_bucket_name}/{s3_key}"
        output_key = f"transcripts/{recipe_id}/transcript.json"

        try:
            resp = self.client.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": media_uri},
                LanguageCode=language_code,
                OutputBucketName=self.settings.s3_bucket_name,
                OutputKey=output_key,
            )
            job = resp["TranscriptionJob"]
            return {
                "job_name": job["TranscriptionJobName"],
                "status": job["TranscriptionJobStatus"],
            }
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to start Transcribe job %s", job_name)
            raise RuntimeError(f"Transcribe start failed: {exc}") from exc

    def get_transcription_status(self, job_name: str) -> dict[str, Any]:
        """Retrieve current status and output URI (if completed) for a Transcribe job."""
        try:
            resp = self.client.get_transcription_job(TranscriptionJobName=job_name)
            job = resp["TranscriptionJob"]
            return {
                "job_name": job["TranscriptionJobName"],
                "status": job["TranscriptionJobStatus"],
                "failure_reason": job.get("FailureReason"),
                "transcript_uri": job.get("Transcript", {}).get("TranscriptFileUri"),
            }
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to get Transcribe status for %s", job_name)
            raise RuntimeError(f"Transcribe status check failed: {exc}") from exc

    def fetch_and_parse_transcript(self, recipe_id: str) -> list[dict[str, Any]]:
        """Download transcript JSON from S3 and extract timestamped segments with confidence."""
        output_key = f"transcripts/{recipe_id}/transcript.json"
        try:
            obj = self.s3_client.get_object(
                Bucket=self.settings.s3_bucket_name, Key=output_key
            )
            raw_data = json.loads(obj["Body"].read().decode("utf-8"))
        except (BotoCoreError, ClientError, json.JSONDecodeError) as exc:
            logger.exception("Failed to fetch/parse transcript %s", output_key)
            raise RuntimeError(f"Transcript retrieval failed: {exc}") from exc

        return self.parse_transcript_segments(raw_data)

    @staticmethod
    def parse_transcript_segments(raw_data: dict[str, Any]) -> list[dict[str, Any]]:
        """Parse Amazon Transcribe JSON into timestamped segments preserving confidence."""
        results = raw_data.get("results", {})
        items = results.get("items", [])
        segments: list[dict[str, Any]] = []
        current_words: list[str] = []
        current_confidences: list[float] = []
        seg_start: float | None = None
        seg_end: float | None = None

        for item in items:
            item_type = item.get("type")
            alternatives = item.get("alternatives", [])
            content = alternatives[0].get("content", "") if alternatives else ""
            confidence_str = alternatives[0].get("confidence") if alternatives else None

            if item_type == "pronunciation":
                start_t = float(item["start_time"]) if "start_time" in item else None
                end_t = float(item["end_time"]) if "end_time" in item else None
                if seg_start is None and start_t is not None:
                    seg_start = start_t
                if end_t is not None:
                    seg_end = end_t
                if content:
                    current_words.append(content)
                if confidence_str is not None:
                    current_confidences.append(float(confidence_str))
            elif item_type == "punctuation" and current_words:
                current_words[-1] = f"{current_words[-1]}{content}"
                if content in (".", "?", "!", "।") and seg_start is not None and seg_end is not None:
                    avg_conf = (
                        round(sum(current_confidences) / len(current_confidences), 4)
                        if current_confidences
                        else None
                    )
                    segments.append(
                        {
                            "start_time": seg_start,
                            "end_time": seg_end,
                            "text": " ".join(current_words),
                            "confidence": avg_conf,
                        }
                    )
                    current_words = []
                    current_confidences = []
                    seg_start = None
                    seg_end = None

        if current_words and seg_start is not None and seg_end is not None:
            avg_conf = (
                round(sum(current_confidences) / len(current_confidences), 4)
                if current_confidences
                else None
            )
            segments.append(
                {
                    "start_time": seg_start,
                    "end_time": seg_end,
                    "text": " ".join(current_words),
                    "confidence": avg_conf,
                }
            )

        return segments

