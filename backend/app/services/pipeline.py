import logging
import os
import tempfile
from typing import Any

from app.agents.pipeline import RecipeAgentPipeline
from app.config import Settings
from app.models.schemas import JobStatus
from app.services.alignment_service import align_audio_and_visual
from app.services.bedrock_service import VisualObservation
from app.services.gemini_visual_service import GeminiVisualService
from app.services.gemini_service import GeminiTranscriptionService
from app.services.dynamodb_service import DynamoDBService
from app.services.s3_service import S3Service
from app.services.video_service import VideoFrameExtractor

logger = logging.getLogger(__name__)

class VideoToRecipePipeline:
    """
        Orchestrates:
        S3 -> Gemini Transcription -> FFmpeg
        -> Gemini Visual Analysis -> Alignment
        -> Strands -> DynamoDB.
    """

    
    def __init__(
        self,
        settings: Settings,
        db: DynamoDBService,
        s3: S3Service,
        gemini: GeminiTranscriptionService | None = None,
        gemini_visual: GeminiVisualService | None = None,
        video_extractor: VideoFrameExtractor | None = None,
        agent_pipeline: RecipeAgentPipeline | None = None,
    ) -> None:
        self.settings = settings
        self.db = db
        self.s3 = s3

        self.gemini = gemini
        self.gemini_visual = gemini_visual

        if settings.gemini_enabled and settings.gemini_api_key:
            if self.gemini is None:
                self.gemini = GeminiTranscriptionService(settings)

            if self.gemini_visual is None:
                self.gemini_visual = GeminiVisualService(settings)

        self.video_extractor = video_extractor or VideoFrameExtractor()
        self.agent_pipeline = agent_pipeline or RecipeAgentPipeline(
            settings=settings
        )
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

    def _analyze_video_frames(
        self,
        s3_key: str,
    ) -> list[VisualObservation]:
        """Extract video frames and analyze them using Gemini."""
        if self.gemini_visual is None:
            raise RuntimeError(
                "Gemini visual service is unavailable. Check GEMINI_API_KEY."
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

            # Sample at most 5 evenly spaced frames.
            max_frames = 5

            if len(frames) > max_frames:
                indices = [
                    round(i * (len(frames) - 1) / (max_frames - 1))
                    for i in range(max_frames)
                ]
                frames = [frames[i] for i in indices]

            logger.info(
                "Analyzing %d representative frames using Gemini.",
                len(frames),
            )

            observations: list[VisualObservation] = []

            for frame in frames:
                observation = self.gemini_visual.analyze_frame(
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

            # Step 1: Transcription using Gemini.
            segments = self._transcribe_with_gemini(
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
