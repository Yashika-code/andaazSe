import json
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from app.agents.pipeline import RecipeAgentPipeline
from app.config import Settings
from app.main import app
from app.models.schemas import JobStatus
from app.services.bedrock_service import VisualObservation
from app.services.dynamodb_service import DynamoDBService
from app.services.pipeline import VideoToRecipePipeline
from app.services.video_service import ExtractedFrame

client = TestClient(app)


def test_video_to_recipe_pipeline_completes_and_saves_to_db():
    settings = Settings(use_in_memory_store=True)
    db = DynamoDBService(settings)
    db.create_recipe_job("rec-1", "uploads/rec-1/raw.mp4")

    mock_s3 = MagicMock()
    mock_transcribe = MagicMock()
    mock_transcribe.start_transcription_job.return_value = {
        "job_name": "andaaz-se-rec-1",
        "status": "IN_PROGRESS",
    }
    mock_transcribe.get_transcription_status.return_value = {
        "job_name": "andaaz-se-rec-1",
        "status": "COMPLETED",
    }
    mock_transcribe.fetch_and_parse_transcript.return_value = [
        {
            "start_time": 10.0,
            "end_time": 15.0,
            "text": "Thoda sa ghee daalo.",
            "confidence": 0.94,
        }
    ]

    mock_video = MagicMock()
    mock_video.extract_frames.return_value = [
        ExtractedFrame(timestamp=12.0, image_bytes=b"jpg", image_format="jpeg")
    ]

    mock_bedrock = MagicMock()
    mock_bedrock.verify_model_available.return_value = True
    mock_bedrock.analyze_frame.return_value = VisualObservation(
        timestamp=12.0,
        observable_action="Ghee being added to pan",
        visual_changes=[],
        confidence=0.9,
        uncertain=False,
    )

    agent_pipeline = RecipeAgentPipeline(
        agent_runner=lambda _p: json.dumps(
            {
                "title": "Gajar Ka Halwa",
                "language_detected": "hi-IN",
                "ingredients": [
                    {
                        "name": "Ghee",
                        "quantity": "thoda sa",
                        "is_vague": True,
                        "source_type": "stated",
                        "evidence_timestamps": [10.0],
                        "uncertain": False,
                    }
                ],
                "steps": [],
                "uncertain_fields": ["duration"],
            }
        )
    )

    pipeline = VideoToRecipePipeline(
        settings=settings,
        db=db,
        s3=mock_s3,
        transcribe=mock_transcribe,
        video_extractor=mock_video,
        bedrock=mock_bedrock,
        agent_pipeline=agent_pipeline,
        poll_interval_seconds=0.0,
    )
    pipeline.run("rec-1")

    saved = db.get_recipe("rec-1")
    assert saved is not None
    assert saved["status"] == JobStatus.COMPLETED.value
    assert saved["title"] == "Gajar Ka Halwa"
    assert saved["ingredients"][0]["quantity"] == "thoda sa"


def test_video_to_recipe_pipeline_marks_failed_on_transcribe_error():
    settings = Settings(use_in_memory_store=True)
    db = DynamoDBService(settings)
    db.create_recipe_job("rec-fail", "uploads/rec-fail/raw.mp4")

    mock_s3 = MagicMock()
    mock_transcribe = MagicMock()
    mock_transcribe.start_transcription_job.side_effect = RuntimeError("Transcribe down")

    pipeline = VideoToRecipePipeline(
        settings=settings,
        db=db,
        s3=mock_s3,
        transcribe=mock_transcribe,
    )
    pipeline.run("rec-fail")

    saved = db.get_recipe("rec-fail")
    assert saved is not None
    assert saved["status"] == JobStatus.FAILED.value
    assert "Transcribe down" in (saved["error_message"] or "")


def test_process_endpoint_returns_503_in_in_memory_mode():
    presign = client.post(
        "/api/uploads/presign",
        json={"filename": "dup.mp4", "content_type": "video/mp4"},
    ).json()
    rid = presign["recipe_id"]

    resp = client.post(f"/api/recipes/{rid}/process")
    assert resp.status_code == 503


def test_s3_verify_object_exists_raises_on_403():
    from botocore.exceptions import ClientError
    from app.services.s3_service import S3Service

    settings = Settings(use_in_memory_store=False)
    s3 = S3Service(settings)
    mock_client = MagicMock()
    mock_client.head_object.side_effect = ClientError(
        {"Error": {"Code": "403", "Message": "Forbidden"}},
        "HeadObject",
    )
    s3._client = mock_client

    import pytest
    with pytest.raises(RuntimeError, match="S3 permission denied"):
        s3.verify_object_exists("uploads/test/raw.mp4")


def test_try_acquire_processing_lock_allows_only_uploaded_and_pending():
    settings = Settings(use_in_memory_store=True)
    db = DynamoDBService(settings)
    db.create_recipe_job("lock-1", "uploads/lock-1/raw.mp4")

    assert db.try_acquire_processing_lock("lock-1") is True
    # Already PROCESSING -> rejected
    assert db.try_acquire_processing_lock("lock-1") is False

    db.update_status("lock-1", JobStatus.COMPLETED)
    # COMPLETED -> rejected
    assert db.try_acquire_processing_lock("lock-1") is False


def test_complete_upload_rejects_missing_s3_object(monkeypatch):
    presign = client.post(
        "/api/uploads/presign",
        json={"filename": "missing.mp4", "content_type": "video/mp4"},
    ).json()
    rid = presign["recipe_id"]

    from app.api import routes
    s3 = routes.get_s3_service(routes.get_settings())
    monkeypatch.setattr(s3, "verify_object_exists", lambda _key: False)

    resp = client.post(f"/api/uploads/{rid}/complete")
    assert resp.status_code == 400
    assert "not found" in resp.json()["detail"].lower()


def test_pipeline_does_not_crash_if_failed_status_update_also_fails():
    settings = Settings(use_in_memory_store=True)
    db = MagicMock()
    db.get_recipe.return_value = {"recipe_id": "r-err", "video_s3_key": "uploads/r-err/raw.mov"}
    db.update_status.side_effect = [None, RuntimeError("DDB unreachable")]

    mock_transcribe = MagicMock()
    mock_transcribe.start_transcription_job.side_effect = RuntimeError("Transcribe error")

    pipeline = VideoToRecipePipeline(
        settings=settings,
        db=db,
        s3=MagicMock(),
        transcribe=mock_transcribe,
    )
    # Should not raise even when secondary FAILED status update fails
    pipeline.run("r-err")


def test_complete_upload_handles_none_from_update_status(monkeypatch):
    presign = client.post(
        "/api/uploads/presign",
        json={"filename": "gone.mp4", "content_type": "video/mp4"},
    ).json()
    rid = presign["recipe_id"]

    from app.api import routes
    db = routes.get_db_service(routes.get_settings())
    monkeypatch.setattr(db, "update_status", lambda *_args, **_kwargs: None)

    resp = client.post(f"/api/uploads/{rid}/complete")
    assert resp.status_code == 404


def test_process_endpoint_rejects_completed_recipe():
    presign = client.post(
        "/api/uploads/presign",
        json={"filename": "done.mp4", "content_type": "video/mp4"},
    ).json()
    rid = presign["recipe_id"]

    from app.api import routes
    db = routes.get_db_service(routes.get_settings())
    db.update_status(rid, JobStatus.COMPLETED)

    resp = client.post(f"/api/recipes/{rid}/process")
    assert resp.status_code == 409
    assert "already completed" in resp.json()["detail"].lower()


def test_s3_presign_get_url_raises_on_client_error():
    from botocore.exceptions import ClientError
    from app.services.s3_service import S3Service

    settings = Settings(use_in_memory_store=False)
    s3 = S3Service(settings)
    mock_client = MagicMock()
    mock_client.generate_presigned_url.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied", "Message": "Denied"}},
        "GetObject",
    )
    s3._client = mock_client

    import pytest
    with pytest.raises(RuntimeError, match="S3 presign GET failed"):
        s3.generate_presigned_get_url("uploads/test/raw.mp4")
