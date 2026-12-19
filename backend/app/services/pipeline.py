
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
from app.services.gemini_service import GeminiTranscriptionService
from app.services.s3_service import S3Service
from app.services.transcribe_service import TranscribeService
from app.services.video_service import VideoFrameExtractor

logger = logging.getLogger(__name__)


class VideoToRecipePipeline:
    """
    Orchestrates:
    S3 -> AWS Transcribe / Gemini fallback -> FFmpeg
    -> Bedrock -> Alignment -> Strands -> DynamoDB.
    """

    def __init__(
        self,
        settings: Settings,
        db: DynamoDBService,
        s3: S3Service,
        transcribe: TranscribeService | None = None,
        gemini: GeminiTranscriptionService | None = None,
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

        self.gemini = gemini
        if self.gemini is None and settings.gemini_enabled:
            if settings.gemini_api_key:
                self.gemini = GeminiTranscriptionService(settings)
            else:
                logger.warning(
                    "Gemini is enabled but GEMINI_API_KEY is missing."
                )

        self.video_extractor = video_extractor or VideoFrameExtractor()
        self.bedrock = bedrock or BedrockVisualService(settings)
        self.agent_pipeline = agent_pipeline or RecipeAgentPipeline()

        self.poll_interval_seconds = poll_interval_seconds
        self.max_poll_attempts = max_poll_attempts

    def _wait_for_transcription(
        self,
        recipe_id: str,
        job_name: str,
    ) -> list[dict[str, Any]]:
        """Wait for AWS Transcribe to finish and retrieve transcript segments."""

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
                reason = (
                    status_info.get("failure_reason")
                    or "Unknown Transcribe error"
                )

                self.db.update_transcription_metadata(
                    recipe_id=recipe_id,
                    transcription_job_name=job_name,
                    transcription_status="FAILED",
                )

                raise RuntimeError(
                    f"Amazon Transcribe job failed: {reason}"
                )

            time.sleep(self.poll_interval_seconds)

        raise RuntimeError("Amazon Transcribe job timed out.")

    def _transcribe_with_gemini(
        self,
        recipe_id: str,
        s3_key: str,
    ) -> list[dict[str, Any]]:
        """Download video, extract audio and transcribe using Gemini."""

        if self.gemini is None:
            raise RuntimeError(
                "Gemini fallback is unavailable. "
                "Check GEMINI_ENABLED and GEMINI_API_KEY."
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            _, ext = os.path.splitext(s3_key)
            ext = ext.lower() if ext else ".mp4"

            local_video = os.path.join(tmpdir, f"raw_video{ext}")
            audio_path = os.path.join(tmpdir, "audio.wav")

            logger.info(
                "Downloading video for Gemini transcription: %s",
                recipe_id,
            )

            self.s3.client.download_file(
                self.settings.s3_bucket_name,
                s3_key,
                local_video,
            )

            self.video_extractor.extract_audio(
                local_video,
                audio_path,
            )

            segments = self.gemini.transcribe_audio(audio_path)

        if not segments:
            raise RuntimeError("Gemini returned an empty transcript.")

        self.db.update_transcription_metadata(
            recipe_id=recipe_id,
            transcription_job_name=f"gemini-{recipe_id}",
            transcription_status="COMPLETED",
            transcript_segments=segments,
        )

        logger.info(
            "Gemini transcription completed: %d segments for recipe_id=%s",
            len(segments),
            recipe_id,
        )

        return segments

    def _transcribe_with_fallback(
        self,
        recipe_id: str,
        s3_key: str,
    ) -> list[dict[str, Any]]:
        """
        Try AWS Transcribe first.
        If AWS fails, use Gemini as the fallback.
        """

        try:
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

            segments = self._wait_for_transcription(
                recipe_id,
                job["job_name"],
            )

            if not segments:
                raise RuntimeError(
                    "Amazon Transcribe returned an empty transcript."
                )

            return segments

        except Exception as aws_error:
            logger.exception(
                "Amazon Transcribe failed for recipe_id=%s. "
                "Attempting Gemini fallback.",
                recipe_id,
            )

            try:
                return self._transcribe_with_gemini(
                    recipe_id=recipe_id,
                    s3_key=s3_key,
                )

            except Exception as gemini_error:
                logger.exception(
                    "Gemini fallback also failed for recipe_id=%s.",
                    recipe_id,
                )

                raise RuntimeError(
                    "Both transcription services failed. "
                    f"AWS error: {aws_error}. "
                    f"Gemini error: {gemini_error}"
                ) from gemini_error

    def _analyze_video_frames(
        self,
        s3_key: str,
    ) -> list[VisualObservation]:
        """Extract video frames and analyze them using Bedrock."""

        if not self.bedrock.verify_model_available():
            raise RuntimeError(
                f"Bedrock multimodal model '{self.bedrock.model_id}' "
                f"is not available in {self.settings.aws_region}."
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            _, ext = os.path.splitext(s3_key)
            ext = ext.lower() if ext else ".mp4"

            local_video = os.path.join(tmpdir, f"raw_video{ext}")
            frames_dir = os.path.join(tmpdir, "frames")

            self.s3.client.download_file(
                self.settings.s3_bucket_name,
                s3_key,
                local_video,
            )

            frames = self.video_extractor.extract_frames(
                local_video,
                frames_dir,
            )

            if not frames:
                raise RuntimeError(
                    "No video frames could be extracted."
                )

            observations: list[VisualObservation] = []

            for frame in frames:
                observation = self.bedrock.analyze_frame(
                    timestamp=frame.timestamp,
                    image_bytes=frame.image_bytes,
                    image_format=frame.image_format,
                )

                observations.append(observation)

            return observations

    def run(self, recipe_id: str) -> None:
        """Execute the full video-to-recipe pipeline and update DynamoDB."""

        record = self.db.get_recipe(recipe_id)

        if not record:
            logger.error(
                "Pipeline aborted: recipe_id=%s not found",
                recipe_id,
            )
            return

        s3_key = record["video_s3_key"]

        try:
            self.db.update_status(
                recipe_id,
                JobStatus.PROCESSING,
            )

            # Step 1: Transcription with Gemini fallback.
            segments = self._transcribe_with_fallback(
                recipe_id=recipe_id,
                s3_key=s3_key,
            )

            # Step 2: Visual analysis.
            visual_observations = self._analyze_video_frames(s3_key)

            # Step 3: Align spoken instructions with visible actions.
            aligned_events = align_audio_and_visual(
                segments,
                visual_observations,
            )

            # Step 4: Extract structured recipe.
            extraction = self.agent_pipeline.extract_recipe(
                recipe_id=recipe_id,
                segments=segments,
                metadata={
                    "video_s3_key": s3_key,
                    "aligned_events": [
                        event.model_dump()
                        for event in aligned_events
                    ],
                },
            )

            # Step 5: Save generated recipe.
            self.db.save_generated_recipe(
                recipe_id=recipe_id,
                recipe_data=extraction.model_dump(),
            )

            logger.info(
                "Pipeline completed successfully for recipe_id=%s",
                recipe_id,
            )

        except Exception as exc:
            logger.exception(
                "Pipeline failed for recipe_id=%s",
                recipe_id,
            )

            try:
                self.db.update_status(
                    recipe_id,
                    JobStatus.FAILED,
                    error_message=str(exc),
                )
            except Exception:
                logger.exception(
                    "Failed to update FAILED status for recipe_id=%s",
                    recipe_id,
                )
