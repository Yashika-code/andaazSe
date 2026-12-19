import logging
import os
import tempfile
import time
from typing import Any
from app.agents.pipeline import RecipeAgentPipeline
from app.config import Settings
from app.models.schemas import JobStatus
from app.services.alignment_service import align_audio_and_visual
from app.services.bedrock_service import BedrockVisualService, VisualObservation
from app.services.dynamodb_service import DynamoDBService
from app.services.s3_service import S3Service
from app.services.transcribe_service import TranscribeService
from app.services.video_service import VideoFrameExtractor

logger = logging.getLogger(__name__)


class VideoToRecipePipeline:
    """Orchestrates S3 -> Transcribe -> FFmpeg -> Bedrock -> Alignment -> Strands -> DynamoDB."""

    def __init__(
        self,
        settings: Settings,
        db: DynamoDBService,
        s3: S3Service,
        transcribe: TranscribeService | None = None,
        video_extractor: VideoFrameExtractor | None = None,
        bedrock: BedrockVisualService | None = None,
        agent_pipeline: RecipeAgentPipeline | None = None,
        poll_interval_seconds: float = 5.0,
        max_poll_attempts: int = 60,
    ) -> None:
        self.settings = settings
        self.db = db
        self.s3 = s3
        self.transcribe = transcribe or TranscribeService(settings)
        self.video_extractor = video_extractor or VideoFrameExtractor()
        self.bedrock = bedrock or BedrockVisualService(settings)
        self.agent_pipeline = agent_pipeline or RecipeAgentPipeline()
        self.poll_interval_seconds = poll_interval_seconds
        self.max_poll_attempts = max_poll_attempts

    def _wait_for_transcription(self, recipe_id: str, job_name: str) -> list[dict[str, Any]]:
        for _ in range(self.max_poll_attempts):
            status_info = self.transcribe.get_transcription_status(job_name)
            job_status = status_info["status"]
            if job_status == "COMPLETED":
                segments = self.transcribe.fetch_and_parse_transcript(recipe_id)
                self.db.update_transcription_metadata(
                    recipe_id=recipe_id,
                    transcription_job_name=job_name,
                    transcription_status="COMPLETED",
                    transcript_segments=segments,
                )
                return segments
            if job_status == "FAILED":
                reason = status_info.get("failure_reason") or "Unknown Transcribe error"
                self.db.update_transcription_metadata(
                    recipe_id=recipe_id,
                    transcription_job_name=job_name,
                    transcription_status="FAILED",
                )
                raise RuntimeError(f"Amazon Transcribe job failed: {reason}")
            time.sleep(self.poll_interval_seconds)

        raise RuntimeError("Amazon Transcribe job timed out.")

    def _analyze_video_frames(self, s3_key: str) -> list[VisualObservation]:
        if not self.bedrock.verify_model_available():
            raise RuntimeError(
                f"Bedrock multimodal model '{self.bedrock.model_id}' is not available in {self.settings.aws_region}."
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            _, ext = os.path.splitext(s3_key)
            ext = ext.lower() if ext else ".mp4"
            local_video = os.path.join(tmpdir, f"raw_video{ext}")
            frames_dir = os.path.join(tmpdir, "frames")
            self.s3.client.download_file(self.settings.s3_bucket_name, s3_key, local_video)
            frames = self.video_extractor.extract_frames(local_video, frames_dir)

            observations: list[VisualObservation] = []
            for frame in frames:
                obs = self.bedrock.analyze_frame(
                    timestamp=frame.timestamp,
                    image_bytes=frame.image_bytes,
                    image_format=frame.image_format,
                )
                observations.append(obs)
            return observations

    def run(self, recipe_id: str) -> None:
        """Execute the full video-to-recipe pipeline and update DynamoDB."""
        record = self.db.get_recipe(recipe_id)
        if not record:
            logger.error("Pipeline aborted: recipe_id=%s not found", recipe_id)
            return

        s3_key = record["video_s3_key"]
        try:
            self.db.update_status(recipe_id, JobStatus.PROCESSING)

            job = self.transcribe.start_transcription_job(
                recipe_id=recipe_id,
                s3_key=s3_key,
                language_code="hi-IN",
            )
            self.db.update_transcription_metadata(
                recipe_id=recipe_id,
                transcription_job_name=job["job_name"],
                transcription_status=job["status"],
            )

            segments = self._wait_for_transcription(recipe_id, job["job_name"])
            visual_observations = self._analyze_video_frames(s3_key)
            aligned_events = align_audio_and_visual(segments, visual_observations)

            extraction = self.agent_pipeline.extract_recipe(
                recipe_id=recipe_id,
                segments=segments,
                metadata={
                    "video_s3_key": s3_key,
                    "aligned_events": [e.model_dump() for e in aligned_events],
                },
            )

            self.db.save_generated_recipe(
                recipe_id=recipe_id,
                recipe_data=extraction.model_dump(),
            )
            logger.info("Pipeline completed successfully for recipe_id=%s", recipe_id)
        except Exception as exc:
            logger.exception("Pipeline failed for recipe_id=%s", recipe_id)
            try:
                self.db.update_status(recipe_id, JobStatus.FAILED, error_message=str(exc))
            except Exception:
                logger.exception("Failed to update FAILED status for recipe_id=%s", recipe_id)
