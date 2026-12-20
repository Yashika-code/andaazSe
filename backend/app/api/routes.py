import logging
import os
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from app.config import Settings, get_settings
from app.models.schemas import VideoURLRequest
from app.services.url_video_service import URLVideoDownloader
from app.models.schemas import (
    JobStatus,
    PresignUploadRequest,
    PresignUploadResponse,
    ProcessingStatusResponse,
    ProcessRecipeResponse,
    RecipeListResponse,
    RecipeResponse,
    RecipeSummary,
    UploadCompleteRequest,
)
from app.services.dynamodb_service import DynamoDBService
from app.services.pipeline import VideoToRecipePipeline
from app.services.s3_service import S3Service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["andaaz-se"])

_db_service_instance: DynamoDBService | None = None
_s3_service_instance: S3Service | None = None


def get_db_service(settings: Settings = Depends(get_settings)) -> DynamoDBService:
    global _db_service_instance
    if _db_service_instance is None:
        _db_service_instance = DynamoDBService(settings)
    return _db_service_instance


def get_s3_service(settings: Settings = Depends(get_settings)) -> S3Service:
    global _s3_service_instance
    if _s3_service_instance is None:
        _s3_service_instance = S3Service(settings)
    return _s3_service_instance


@router.get("/health")
def health_check(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}


@router.post("/uploads/presign", response_model=PresignUploadResponse)
def create_video_upload(
    payload: PresignUploadRequest,
    settings: Settings = Depends(get_settings),
    db: DynamoDBService = Depends(get_db_service),
    s3: S3Service = Depends(get_s3_service),
) -> PresignUploadResponse:
    if payload.content_type not in settings.allowed_video_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported content_type '{payload.content_type}'. "
                f"Allowed: {', '.join(settings.allowed_video_types)}"
            ),
        )

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if payload.file_size_bytes is not None and payload.file_size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File size exceeds maximum limit of {settings.max_upload_size_mb} MB.",
        )

    recipe_id = str(uuid.uuid4())
    _, ext = os.path.splitext(payload.filename)
    ext = ext.lower() if ext else ".mp4"
    s3_key = f"uploads/{recipe_id}/raw{ext}"

    upload_url = s3.generate_presigned_put_url(s3_key, payload.content_type)
    db.create_recipe_job(recipe_id=recipe_id, video_s3_key=s3_key)
    logger.info("Initialized upload for recipe_id=%s", recipe_id)

    return PresignUploadResponse(
        recipe_id=recipe_id,
        upload_url=upload_url,
        s3_key=s3_key,
        expires_in=settings.presign_expiry_seconds,
    )


@router.post("/uploads/{recipe_id}/complete", response_model=ProcessingStatusResponse)
def confirm_upload_complete(
    recipe_id: str,
    payload: UploadCompleteRequest | None = None,
    db: DynamoDBService = Depends(get_db_service),
    s3: S3Service = Depends(get_s3_service),
) -> ProcessingStatusResponse:
    existing = db.get_recipe(recipe_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found.",
        )

    if payload and payload.s3_key and payload.s3_key != existing["video_s3_key"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Provided s3_key does not match the initialized upload.",
        )

    if not s3.verify_object_exists(existing["video_s3_key"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded S3 object not found.",
        )

    updated = db.update_status(recipe_id, JobStatus.UPLOADED)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found.",
        )
    logger.info("Confirmed upload completion for recipe_id=%s", recipe_id)
    return ProcessingStatusResponse(
        recipe_id=recipe_id,
        status=JobStatus(updated["status"]),
        updated_at=updated["updated_at"],
        error_message=updated.get("error_message"),
    )


@router.post(
    "/recipes/{recipe_id}/process",
    response_model=ProcessRecipeResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_recipe_processing(
    recipe_id: str,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    db: DynamoDBService = Depends(get_db_service),
    s3: S3Service = Depends(get_s3_service),
) -> ProcessRecipeResponse:
    existing = db.get_recipe(recipe_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found.",
        )

    if existing["status"] == JobStatus.COMPLETED.value:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Recipe is already completed.",
        )

    if settings.use_in_memory_store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AWS processing pipeline is disabled in in-memory mode.",
        )

    if not db.try_acquire_processing_lock(recipe_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to acquire processing lock for this recipe.",
        )

    pipeline = VideoToRecipePipeline(settings=settings, db=db, s3=s3)
    background_tasks.add_task(pipeline.run, recipe_id)

    logger.info("Queued processing job for recipe_id=%s", recipe_id)
    return ProcessRecipeResponse(
        recipe_id=recipe_id,
        status=JobStatus.PROCESSING,
        message="Video processing job created.",
    )


@router.post(
    "/recipes/from-url",
    response_model=ProcessRecipeResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_recipe_from_url(
    payload: VideoURLRequest,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_settings),
    db: DynamoDBService = Depends(get_db_service),
    s3: S3Service = Depends(get_s3_service),
) -> ProcessRecipeResponse:

    if settings.use_in_memory_store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Video URL processing requires AWS configuration.",
        )

    downloader = URLVideoDownloader(settings)
    local_path = None
    recipe_id = str(uuid.uuid4())
    s3_key = f"uploads/{recipe_id}/raw.mp4"
    job_created = False

    try:
        # Step 1: Download and validate the video.
        local_path = downloader.download(payload.url)

        # Step 2: Create the DynamoDB job.
        db.create_recipe_job(
            recipe_id=recipe_id,
            video_s3_key=s3_key,
        )
        job_created = True

        # Step 3: Upload the downloaded video to private S3.
        s3.upload_file(
            local_path=str(local_path),
            s3_key=s3_key,
            content_type="video/mp4",
        )

        # Step 4: Mark the upload as completed.
        updated = db.update_status(
            recipe_id,
            JobStatus.UPLOADED,
        )

        if not updated:
            raise RuntimeError("Could not update recipe upload status.")

        # Step 5: Acquire processing lock.
        if not db.try_acquire_processing_lock(recipe_id):
            raise RuntimeError("Could not acquire recipe processing lock.")

        # Step 6: Start the existing pipeline.
        pipeline = VideoToRecipePipeline(
            settings=settings,
            db=db,
            s3=s3,
        )

        background_tasks.add_task(pipeline.run, recipe_id)

        logger.info(
            "Video URL processing queued for recipe_id=%s",
            recipe_id,
        )

        return ProcessRecipeResponse(
            recipe_id=recipe_id,
            status=JobStatus.PROCESSING,
            message="Video URL accepted. Recipe processing started.",
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception("Video URL processing failed.")

        if job_created:
            try:
                db.update_status(
                    recipe_id,
                    JobStatus.FAILED,
                    error_message=str(exc),
                )
            except Exception:
                logger.exception("Could not update failed recipe status.")

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Could not process the supplied video URL.",
        ) from exc

    finally:
        if local_path:
            downloader.cleanup(local_path)


@router.get("/recipes/{recipe_id}/status", response_model=ProcessingStatusResponse)
def get_processing_status(
    recipe_id: str,
    db: DynamoDBService = Depends(get_db_service),
) -> ProcessingStatusResponse:
    item = db.get_recipe(recipe_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found.",
        )
    return ProcessingStatusResponse(
        recipe_id=item["recipe_id"],
        status=JobStatus(item["status"]),
        updated_at=item["updated_at"],
        error_message=item.get("error_message"),
    )


@router.get("/recipes/{recipe_id}", response_model=RecipeResponse)
def get_recipe(
    recipe_id: str,
    settings: Settings = Depends(get_settings),
    db: DynamoDBService = Depends(get_db_service),
    s3: S3Service = Depends(get_s3_service),
) -> RecipeResponse:
    item = db.get_recipe(recipe_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found.",
        )

    video_url = s3.generate_presigned_get_url(item["video_s3_key"])
    if not settings.use_in_memory_store and video_url is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to generate presigned video URL.",
        )
    return RecipeResponse(
        recipe_id=item["recipe_id"],
        status=JobStatus(item["status"]),
        created_at=item["created_at"],
        updated_at=item["updated_at"],
        video_s3_key=item["video_s3_key"],
        video_url=video_url,
        title=item.get("title"),
        language_detected=item.get("language_detected"),
        ingredients=item.get("ingredients", []),
        steps=item.get("steps", []),
        conflicts=item.get("conflicts", []),
        uncertain_fields=item.get("uncertain_fields", []),
        error_message=item.get("error_message"),
    )


@router.get("/recipes", response_model=RecipeListResponse)
def list_recipes(
    db: DynamoDBService = Depends(get_db_service),
) -> RecipeListResponse:
    items = db.list_recipes()
    summaries = [
        RecipeSummary(
            recipe_id=item["recipe_id"],
            title=item.get("title"),
            status=JobStatus(item["status"]),
            created_at=item["created_at"],
            language_detected=item.get("language_detected"),
        )
        for item in items
    ]
    return RecipeListResponse(recipes=summaries)


@router.delete("/recipes/{recipe_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recipe(
    recipe_id: str,
    db: DynamoDBService = Depends(get_db_service),
) -> None:
    deleted = db.delete_recipe(recipe_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Recipe not found.",
        )
    logger.info("Deleted recipe_id=%s", recipe_id)

