import json
from unittest.mock import MagicMock
import pytest
from app.config import Settings
from app.services.alignment_service import align_audio_and_visual
from app.services.bedrock_service import BedrockVisualService, VisualObservation
from app.services.video_service import VideoFrameExtractor


def test_frame_extractor_validates_config():
    with pytest.raises(ValueError):
        VideoFrameExtractor(interval_seconds=0)
    with pytest.raises(ValueError):
        VideoFrameExtractor(max_frames=-1)


def test_bedrock_visual_service_with_mocked_converse():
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
                                "observable_action": "Milk being poured into the cooking vessel.",
                                "visual_changes": ["Liquid level rises in kadhai"],
                                "confidence": 0.91,
                                "uncertain": False,
                            }
                        )
                    }
                ]
            }
        }
    }
    service._runtime = mock_runtime

    obs = service.analyze_frame(timestamp=110.0, image_bytes=b"fake-jpeg-bytes")
    assert obs.timestamp == 110.0
    assert obs.observable_action == "Milk being poured into the cooking vessel."
    assert obs.confidence == 0.91
    assert obs.uncertain is False


def test_alignment_keeps_audio_and_visual_separate_and_does_not_force_match():
    transcript_segments = [
        {
            "start_time": 108.0,
            "end_time": 112.0,
            "text": "Ab doodh daal do.",
            "confidence": 0.95,
        }
    ]
    visual_observations = [
        VisualObservation(
            timestamp=110.0,
            observable_action="Milk being poured into the cooking vessel.",
            visual_changes=[],
            confidence=0.91,
            uncertain=False,
        ),
        VisualObservation(
            timestamp=250.0,
            observable_action="Cardamom pods added.",
            visual_changes=[],
            confidence=0.82,
            uncertain=False,
        ),
    ]

    events = align_audio_and_visual(
        transcript_segments, visual_observations, window_seconds=5.0
    )
    assert len(events) == 2

    # Matched event
    assert events[0].aligned is True
    assert events[0].spoken_text == "Ab doodh daal do."
    assert len(events[0].visual_observations) == 1
    assert events[0].visual_observations[0].timestamp == 110.0

    # Unmatched visual-only event (not forced to match audio)
    assert events[1].aligned is False
    assert events[1].spoken_text is None
    assert events[1].visual_observations[0].timestamp == 250.0

