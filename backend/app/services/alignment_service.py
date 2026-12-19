from typing import Any
from pydantic import BaseModel, Field
from app.services.bedrock_service import VisualObservation


class AlignedEvent(BaseModel):
    """Keeps spoken information and visual observations in separate fields."""

    audio_start_time: float | None = None
    audio_end_time: float | None = None
    spoken_text: str | None = None
    audio_confidence: float | None = None
    visual_observations: list[VisualObservation] = Field(default_factory=list)
    aligned: bool = False


def align_audio_and_visual(
    transcript_segments: list[dict[str, Any]],
    visual_observations: list[VisualObservation],
    window_seconds: float = 5.0,
) -> list[AlignedEvent]:
    """
    Match spoken segments with visual observations within +/- `window_seconds`.
    Never forces a match when timestamps do not align.
    """
    events: list[AlignedEvent] = []
    matched_visual_indices: set[int] = set()

    for seg in transcript_segments:
        start_t = float(seg["start_time"])
        end_t = float(seg["end_time"])
        matched_obs: list[VisualObservation] = []

        for idx, obs in enumerate(visual_observations):
            if (start_t - window_seconds) <= obs.timestamp <= (end_t + window_seconds):
                matched_obs.append(obs)
                matched_visual_indices.add(idx)

        events.append(
            AlignedEvent(
                audio_start_time=start_t,
                audio_end_time=end_t,
                spoken_text=seg.get("text"),
                audio_confidence=seg.get("confidence"),
                visual_observations=matched_obs,
                aligned=len(matched_obs) > 0,
            )
        )

    # Preserve unmatched visual-only observations without forcing an audio match
    for idx, obs in enumerate(visual_observations):
        if idx not in matched_visual_indices:
            events.append(
                AlignedEvent(
                    audio_start_time=None,
                    audio_end_time=None,
                    spoken_text=None,
                    audio_confidence=None,
                    visual_observations=[obs],
                    aligned=False,
                )
            )

    return events

