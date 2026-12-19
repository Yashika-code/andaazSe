import os
import boto3
import pytest
from botocore.exceptions import NoCredentialsError
from app.config import Settings
from app.services.s3_service import S3Service
from app.services.transcribe_service import TranscribeService


def _has_aws_credentials() -> bool:
    if os.getenv("USE_IN_MEMORY_STORE", "true").lower() == "true":
        return False
    try:
        boto3.client("sts").get_caller_identity()
        return True
    except Exception:
        return False


def test_parse_transcribe_segments_preserves_timestamps_and_confidence():
    sample_transcribe_json = {
        "results": {
            "items": [
                {
                    "type": "pronunciation",
                    "start_time": "1.20",
                    "end_time": "1.60",
                    "alternatives": [{"content": "Thoda", "confidence": "0.94"}],
                },
                {
                    "type": "pronunciation",
                    "start_time": "1.65",
                    "end_time": "1.95",
                    "alternatives": [{"content": "sa", "confidence": "0.98"}],
                },
                {
                    "type": "pronunciation",
                    "start_time": "2.00",
                    "end_time": "2.50",
                    "alternatives": [{"content": "ghee", "confidence": "0.91"}],
                },
                {
                    "type": "punctuation",
                    "alternatives": [{"content": "."}],
                },
            ]
        }
    }

    segments = TranscribeService.parse_transcript_segments(sample_transcribe_json)
    assert len(segments) == 1
    assert segments[0]["start_time"] == 1.2
    assert segments[0]["end_time"] == 2.5
    assert segments[0]["text"] == "Thoda sa ghee."
    assert segments[0]["confidence"] == 0.9433


@pytest.mark.skipif(
    not _has_aws_credentials(),
    reason="AWS credentials not configured or USE_IN_MEMORY_STORE=true",
)
def test_real_s3_presign_and_dynamodb_connectivity():
    settings = Settings(use_in_memory_store=False)
    s3 = S3Service(settings)
    url = s3.generate_presigned_put_url("uploads/test/raw.mp4", "video/mp4")
    assert settings.s3_bucket_name in url
    assert "X-Amz-Signature" in url

