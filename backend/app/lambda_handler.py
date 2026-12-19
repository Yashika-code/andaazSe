import logging
from typing import Any
from app.config import get_settings
from app.models.schemas import JobStatus
from app.services.dynamodb_service import DynamoDBService
from app.services.transcribe_service import TranscribeService

logger = logging.getLogger(__name__)


def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """
    Optional AWS Lambda handler for asynchronous video processing.
    Triggered by S3 ObjectCreated events on `uploads/{recipe_id}/raw.*`.
    """
    settings = get_settings()
    db = DynamoDBService(settings)
    transcribe = TranscribeService(settings)

    processed = []
    for record in event.get("Records", []):
        s3_info = record.get("s3", {})
        s3_key = s3_info.get("object", {}).get("key", "")
        parts = s3_key.split("/")
        if len(parts) < 3 or parts[0] != "uploads":
            logger.warning("Skipping non-upload S3 key: %s", s3_key)
            continue

        recipe_id = parts[1]
        try:
            db.update_status(recipe_id, JobStatus.PROCESSING)
            job = transcribe.start_transcription_job(
                recipe_id=recipe_id,
                s3_key=s3_key,
                language_code="hi-IN",
            )
            db.update_transcription_metadata(
                recipe_id=recipe_id,
                transcription_job_name=job["job_name"],
                transcription_status=job["status"],
            )
            processed.append({"recipe_id": recipe_id, "job_name": job["job_name"]})
        except Exception as exc:
            logger.exception("Lambda processing failed for recipe_id=%s", recipe_id)
            db.update_status(recipe_id, JobStatus.FAILED, error_message=str(exc))

    return {"statusCode": 200, "processed": processed}

