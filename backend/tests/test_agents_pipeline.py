import json
import pytest
from app.agents.pipeline import RecipeAgentPipeline


SAMPLE_SEGMENTS = [
    {
        "start_time": 10.0,
        "end_time": 15.5,
        "text": "Kadhai mein thoda sa desi ghee daalenge.",
        "confidence": 0.95,
    },
    {
        "start_time": 16.0,
        "end_time": 24.0,
        "text": "Ab 1 kg laal gajar daal ke dheemi aanch par bhunenge jab tak ghee na chhode.",
        "confidence": 0.92,
    },
]


def test_pipeline_extracts_and_preserves_vague_quantities():
    mock_response = json.dumps(
        {
            "title": "Gajar Ka Halwa",
            "language_detected": "hi-IN",
            "temperature": None,
            "duration": None,
            "ingredients": [
                {
                    "name": "Desi Ghee",
                    "quantity": "thoda sa",
                    "is_vague": True,
                    "source_type": "stated",
                    "evidence_timestamps": [10.0],
                    "uncertain": False,
                },
                {
                    "name": "Laal Gajar",
                    "quantity": "1 kg",
                    "is_vague": False,
                    "source_type": "stated",
                    "evidence_timestamps": [16.0],
                    "uncertain": False,
                },
            ],
            "steps": [
                {
                    "step_number": 1,
                    "instruction": "Add thoda sa desi ghee to the kadhai.",
                    "traditional_cues": [],
                    "start_time": 10.0,
                    "end_time": 15.5,
                    "source_type": "stated",
                    "evidence": [
                        {
                            "type": "audio",
                            "timestamp": 10.0,
                            "excerpt": "Kadhai mein thoda sa desi ghee daalenge.",
                        }
                    ],
                },
                {
                    "step_number": 2,
                    "instruction": "Add 1 kg red carrots and roast on low flame until ghee separates.",
                    "traditional_cues": [
                        {
                            "cue_type": "texture",
                            "description": "Roast until ghee separates (jab tak ghee na chhode).",
                            "source_type": "stated",
                        }
                    ],
                    "start_time": 16.0,
                    "end_time": 24.0,
                    "source_type": "stated",
                    "evidence": [
                        {
                            "type": "audio",
                            "timestamp": 16.0,
                            "excerpt": "Ab 1 kg laal gajar daal ke dheemi aanch par bhunenge jab tak ghee na chhode.",
                        }
                    ],
                },
            ],
            "conflicts": [],
            "uncertain_fields": ["duration", "temperature"],
            "clarification_questions": [
                "Approximately how many minutes did roasting the carrots take?"
            ],
        }
    )

    pipeline = RecipeAgentPipeline(agent_runner=lambda _prompt: mock_response)
    result = pipeline.extract_recipe("test-123", SAMPLE_SEGMENTS)

    assert result.title == "Gajar Ka Halwa"
    assert result.temperature is None
    assert result.duration is None
    assert result.ingredients[0].quantity == "thoda sa"
    assert result.ingredients[0].is_vague is True
    assert "duration" in result.uncertain_fields
    assert len(result.clarification_questions) == 1


def test_pipeline_rejects_empty_segments():
    pipeline = RecipeAgentPipeline(agent_runner=lambda _prompt: "{}")
    with pytest.raises(ValueError, match="empty transcript segments"):
        pipeline.extract_recipe("test-123", [])


def test_pipeline_uses_heuristic_fallback_on_invalid_json_output(monkeypatch):
    pipeline = RecipeAgentPipeline(
        agent_runner=lambda _prompt: "not-valid-json"
    )

    # Prevent a real OpenAI API call during testing.
    monkeypatch.setattr(
        pipeline,
        "_run_openai_agent",
        lambda _prompt: (_ for _ in ()).throw(
            RuntimeError("Mock OpenAI failure")
        ),
    )

    result = pipeline.extract_recipe("test-123", SAMPLE_SEGMENTS)

    assert result is not None
    assert len(result.steps) > 0
    assert result.steps[0].start_time == 10.0
    assert result.steps[0].end_time == 15.5
