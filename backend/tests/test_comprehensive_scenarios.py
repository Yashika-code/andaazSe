import json
from unittest.mock import MagicMock
import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient
from app.agents.pipeline import RecipeAgentPipeline
from app.config import Settings
from app.main import app
from app.services.alignment_service import align_audio_and_visual
from app.services.bedrock_service import BedrockVisualService, VisualObservation
from app.services.transcribe_service import TranscribeService

client = TestClient(app)


def _mock_agent_response(payload: dict) -> RecipeAgentPipeline:
    return RecipeAgentPipeline(agent_runner=lambda _p: json.dumps(payload))


def test_01_clear_hindi_cooking_instructions():
    segments = [
        {"start_time": 0.0, "end_time": 5.0, "text": "Kadhai mein ghee garam karein.", "confidence": 0.96}
    ]
    pipeline = _mock_agent_response(
        {
            "title": "Gajar Ka Halwa",
            "language_detected": "hi-IN",
            "ingredients": [
                {
                    "name": "Ghee",
                    "quantity": None,
                    "is_vague": True,
                    "source_type": "stated",
                    "evidence_timestamps": [0.0],
                    "uncertain": True,
                }
            ],
            "steps": [
                {
                    "step_number": 1,
                    "instruction": "Heat ghee in a kadhai.",
                    "traditional_cues": [],
                    "start_time": 0.0,
                    "end_time": 5.0,
                    "source_type": "stated",
                    "evidence": [{"type": "audio", "timestamp": 0.0, "excerpt": "Kadhai mein ghee garam karein."}],
                }
            ],
            "uncertain_fields": ["ghee_quantity", "duration"],
        }
    )
    res = pipeline.extract_recipe("r1", segments)
    assert res.title == "Gajar Ka Halwa"
    assert res.ingredients[0].quantity is None
    assert "duration" in res.uncertain_fields


def test_02_hinglish_cooking_instructions():
    segments = [
        {"start_time": 2.0, "end_time": 7.0, "text": "Ab half cup sugar add karke mix karo.", "confidence": 0.91}
    ]
    pipeline = _mock_agent_response(
        {
            "title": None,
            "language_detected": "hi-IN",
            "ingredients": [
                {
                    "name": "Sugar",
                    "quantity": "half cup",
                    "is_vague": False,
                    "source_type": "stated",
                    "evidence_timestamps": [2.0],
                    "uncertain": False,
                }
            ],
            "steps": [],
            "uncertain_fields": ["title"],
        }
    )
    res = pipeline.extract_recipe("r2", segments)
    assert res.title is None
    assert res.ingredients[0].quantity == "half cup"


def test_03_vague_quantities_preserved():
    segments = [
        {"start_time": 4.0, "end_time": 8.0, "text": "Thoda sa namak daal do.", "confidence": 0.93}
    ]
    pipeline = _mock_agent_response(
        {
            "ingredients": [
                {
                    "name": "Salt",
                    "quantity": "thoda sa",
                    "is_vague": True,
                    "source_type": "stated",
                    "evidence_timestamps": [4.0],
                    "uncertain": False,
                }
            ],
            "steps": [],
        }
    )
    res = pipeline.extract_recipe("r3", segments)
    assert res.ingredients[0].quantity == "thoda sa"
    assert res.ingredients[0].is_vague is True


def test_04_missing_ingredient_quantities_marked_uncertain():
    segments = [
        {"start_time": 1.0, "end_time": 4.0, "text": "Elaichi daal denge.", "confidence": 0.9}
    ]
    pipeline = _mock_agent_response(
        {
            "ingredients": [
                {
                    "name": "Elaichi",
                    "quantity": None,
                    "is_vague": True,
                    "source_type": "stated",
                    "evidence_timestamps": [1.0],
                    "uncertain": True,
                }
            ],
            "uncertain_fields": ["elaichi_quantity"],
        }
    )
    res = pipeline.extract_recipe("r4", segments)
    assert res.ingredients[0].quantity is None
    assert res.ingredients[0].uncertain is True


def test_05_and_06_background_noise_and_low_confidence_transcription():
    noisy_json = {
        "results": {
            "items": [
                {
                    "type": "pronunciation",
                    "start_time": "0.50",
                    "end_time": "1.10",
                    "alternatives": [{"content": "garam", "confidence": "0.32"}],
                },
                {"type": "punctuation", "alternatives": [{"content": "."}]},
            ]
        }
    }
    segments = TranscribeService.parse_transcript_segments(noisy_json)
    assert len(segments) == 1
    assert segments[0]["confidence"] == 0.32


def test_07_missing_video_frames_does_not_fabricate_visuals():
    segments = [{"start_time": 10.0, "end_time": 14.0, "text": "Doodh daalo.", "confidence": 0.9}]
    events = align_audio_and_visual(segments, visual_observations=[], window_seconds=5.0)
    assert len(events) == 1
    assert events[0].aligned is False
    assert events[0].visual_observations == []


def test_08_unclear_cooking_actions_marked_uncertain():
    settings = Settings(use_in_memory_store=True)
    service = BedrockVisualService(settings)
    mock_runtime = MagicMock()
    mock_runtime.converse.return_value = {
        "output": {
            "message": {
                "content": [
                    {
                        "text": json.dumps(
                            {
                                "observable_action": None,
                                "visual_changes": [],
                                "confidence": 0.25,
                                "uncertain": True,
                            }
                        )
                    }
                ]
            }
        }
    }
    service._runtime = mock_runtime
    obs = service.analyze_frame(timestamp=12.0, image_bytes=b"blurry")
    assert obs.observable_action is None
    assert obs.uncertain is True


def test_09_audio_video_timestamp_mismatch_not_forced():
    segments = [{"start_time": 10.0, "end_time": 12.0, "text": "Ghee daalo.", "confidence": 0.9}]
    visuals = [
        VisualObservation(
            timestamp=60.0,
            observable_action="Sugar added.",
            visual_changes=[],
            confidence=0.9,
            uncertain=False,
        )
    ]
    events = align_audio_and_visual(segments, visuals, window_seconds=5.0)
    assert len(events) == 2
    assert all(e.aligned is False for e in events)


def test_10_contradictory_cooking_instructions_flagged():
    segments = [{"start_time": 5.0, "end_time": 9.0, "text": "Sirf 1 chammach ghee.", "confidence": 0.9}]
    pipeline = _mock_agent_response(
        {
            "conflicts": [
                {
                    "timestamp": 5.0,
                    "audio_claim": "1 spoon ghee",
                    "video_observation": "Full bowl of ghee poured",
                    "description": "Quantity mismatch between audio and video",
                }
            ]
        }
    )
    res = pipeline.extract_recipe("r10", segments)
    assert len(res.conflicts) == 1


def test_11_failed_aws_transcribe_job_raises_error():
    settings = Settings(use_in_memory_store=False)
    service = TranscribeService(settings)
    mock_client = MagicMock()
    mock_client.start_transcription_job.side_effect = ClientError(
        {"Error": {"Code": "BadRequestException", "Message": "Invalid media"}},
        "StartTranscriptionJob",
    )
    service._client = mock_client
    with pytest.raises(RuntimeError, match="Transcribe start failed"):
        service.start_transcription_job("r11", "uploads/r11/raw.mp4")


def test_12_failed_bedrock_request_raises_error():
    settings = Settings(use_in_memory_store=True)
    service = BedrockVisualService(settings)
    mock_runtime = MagicMock()
    mock_runtime.converse.side_effect = ClientError(
        {"Error": {"Code": "ThrottlingException", "Message": "Rate exceeded"}},
        "Converse",
    )
    service._runtime = mock_runtime
    with pytest.raises(RuntimeError, match="Visual analysis failed"):
        service.analyze_frame(1.0, b"bytes")


def test_13_large_video_upload_rejected():
    resp = client.post(
        "/api/uploads/presign",
        json={
            "filename": "large.mp4",
            "content_type": "video/mp4",
            "file_size_bytes": 250 * 1024 * 1024,
        },
    )
    assert resp.status_code == 400


def test_14_interrupted_processing_job_can_be_retried_safely():
    from app.config import Settings
    from app.models.schemas import JobStatus
    from app.services.dynamodb_service import DynamoDBService

    db = DynamoDBService(Settings(use_in_memory_store=True))
    db.create_recipe_job("retry-1", "uploads/retry-1/raw.mp4")
    assert db.try_acquire_processing_lock("retry-1") is True
    # Simulate interrupted job marked FAILED, then reset to UPLOADED for retry
    db.update_status("retry-1", JobStatus.FAILED, error_message="Interrupted")
    db.update_status("retry-1", JobStatus.UPLOADED)
    assert db.try_acquire_processing_lock("retry-1") is True

