
import json
import logging
import re
from typing import Any, Callable

from pydantic import BaseModel, Field, ValidationError

from app.config import Settings, get_settings
from app.models.schemas import ConflictFlag, Ingredient, RecipeStep

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """
You are an expert culinary archivist for "Andaaz Se".

Convert Hindi/Hinglish cooking transcripts with timestamps into a
structured, beginner-friendly recipe.

STRICT ACCURACY RULES:
1. NEVER invent ingredient quantities, cooking durations, or temperatures.
2. NEVER convert vague expressions like "thoda sa", "andaaz se",
   or "swaad anusaar" into grams or millilitres.
3. Preserve original Hindi/Hinglish expressions.
4. Distinguish stated information from AI inference.
5. If temperature or duration is not explicitly stated, use null.
6. Preserve source timestamps and exact transcript excerpts in evidence.
7. Identify contradictory instructions in conflicts.
8. Add clarification questions when essential information is missing.
9. Use exactly these top-level keys:
   title, language_detected, temperature, duration, ingredients,
   steps, conflicts, uncertain_fields, clarification_questions.
10. Do not use "instructions". Use "steps".
11. Every ingredient must contain:
    name, quantity, is_vague, source_type, evidence_timestamps, uncertain.
12. Every step must contain:
    step_number, instruction, traditional_cues, start_time,
    end_time, source_type, evidence, uncertain.
13. Every evidence item must contain:
    type, timestamp, excerpt.
14. Use transcript segment timestamps for audio evidence.
15. Step start_time and end_time must come from corresponding
    transcript evidence timestamps.
16. Do not fabricate evidence or timestamps.
17. Every conflict must contain:
    timestamp, audio_claim, video_observation, description.
18. Return ONLY valid JSON.
19. traditional_cues must contain:
    cue_type, description, source_type.
    cue_type must be colour, texture, consistency, aroma, or sound.
"""


def parse_timestamp(value: Any) -> float | None:
    """Convert numeric timestamps or timestamp strings into seconds."""

    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, (int, float)):
        return float(value) if value >= 0 else None

    value = str(value).strip()

    if not value:
        return None

    value = value.split("-", 1)[0].strip()

    try:
        parts = value.split(":")

        if len(parts) == 1:
            seconds = float(parts[0])
        elif len(parts) == 2:
            minutes, seconds_part = parts
            seconds = float(minutes) * 60 + float(seconds_part)
        elif len(parts) == 3:
            hours, minutes, seconds_part = parts
            seconds = (
                float(hours) * 3600
                + float(minutes) * 60
                + float(seconds_part)
            )
        else:
            return None

        return seconds if seconds >= 0 else None

    except (ValueError, TypeError):
        return None


def clean_json_output(raw_output: str) -> str:
    """Remove Markdown fences and surrounding text from model output."""

    raw_output = raw_output.strip()

    raw_output = re.sub(
        r"^```(?:json)?\s*",
        "",
        raw_output,
        count=1,
        flags=re.IGNORECASE,
    )

    raw_output = re.sub(r"\s*```$", "", raw_output)

    start = raw_output.find("{")
    end = raw_output.rfind("}")

    if start == -1 or end == -1 or end < start:
        raise ValueError("No valid JSON object found in model output.")

    return raw_output[start:end + 1].strip()


def normalize_evidence(
    evidence_items: list[dict[str, Any]],
    default_type: str = "audio",
) -> list[dict[str, Any]]:
    """Normalize evidence into the application's evidence schema."""

    normalized = []

    for item in evidence_items:
        if not isinstance(item, dict):
            continue

        timestamp = item.get("timestamp")

        if timestamp is None:
            timestamp = item.get("start_time")

        parsed_timestamp = parse_timestamp(timestamp)

        if parsed_timestamp is None:
            continue

        evidence_type = item.get("type", default_type)

        if evidence_type not in {"audio", "video"}:
            continue

        excerpt = (
            item.get("excerpt")
            or item.get("transcript_excerpt")
            or item.get("description")
            or ""
        )

        normalized.append({
            "type": evidence_type,
            "timestamp": parsed_timestamp,
            "excerpt": str(excerpt),
        })

    return normalized


def normalize_clarification_questions(
    questions: Any,
) -> list[str]:
    """Convert clarification question objects into plain strings."""

    if not isinstance(questions, list):
        return []

    normalized = []

    for question in questions:
        if isinstance(question, str) and question.strip():
            normalized.append(question.strip())

        elif isinstance(question, dict):
            text = question.get("question")

            if isinstance(text, str) and text.strip():
                normalized.append(text.strip())

    return normalized


def normalize_source_type(value: Any) -> str:
    """Normalize model source labels to the application's schema."""
    if not isinstance(value, str):
        return "stated"

    value = value.strip().lower()

    source_mapping = {
        "transcript": "stated",
        "spoken": "stated",
        "audio": "stated",
        "explicit": "stated",
        "visual": "observed",
        "video": "observed",
        "ai_inferred": "inferred",
    }

    normalized = source_mapping.get(value, value)

    if normalized not in {"stated", "observed", "inferred"}:
        return "stated"

    return normalized



def normalize_recipe_output(parsed: dict[str, Any]) -> dict[str, Any]:
    """Normalize model output into the application's Pydantic schema."""

    normalized_ingredients = []

    vague_terms = (
        "thoda",
        "andaaz",
        "swad anusar",
        "swaad anusaar",
        "as needed",
        "to taste",
    )

    for ingredient in parsed.get("ingredients", []):
        if not isinstance(ingredient, dict):
            continue

        item = dict(ingredient)

        item["source_type"] = normalize_source_type(
            item.get("source_type", "stated")
        )

        if item.get("quantity") is None:
            amount = item.pop("amount", None)
            unit = item.pop("unit", None)

            if amount is not None:
                item["quantity"] = (
                    f"{amount} {unit}".strip()
                    if unit else str(amount)
                )

        item.pop("name_hindi", None)
        item.pop("preparation", None)
        item.pop("unit", None)

        quantity = item.get("quantity") or ""

        item["is_vague"] = item.get(
            "is_vague",
            any(term in str(quantity).lower() for term in vague_terms),
        )

        raw_timestamps = item.get("evidence_timestamps", [])
        timestamps = []

        if isinstance(raw_timestamps, list):
            for raw_timestamp in raw_timestamps:
                parsed_timestamp = parse_timestamp(raw_timestamp)
                if parsed_timestamp is not None:
                    timestamps.append(parsed_timestamp)

        evidence = item.pop("evidence", [])

        if isinstance(evidence, list):
            for evidence_item in evidence:
                if not isinstance(evidence_item, dict):
                    continue

                timestamp = evidence_item.get(
                    "timestamp",
                    evidence_item.get("start_time"),
                )

                parsed_timestamp = parse_timestamp(timestamp)

                if parsed_timestamp is not None:
                    timestamps.append(parsed_timestamp)

        item["evidence_timestamps"] = sorted(set(timestamps))
        item.setdefault("uncertain", False)

        normalized_ingredients.append(item)

    parsed["ingredients"] = normalized_ingredients

    normalized_steps = []

    for step in parsed.get("steps", []):
        if not isinstance(step, dict):
            continue

        item = dict(step)

        item["source_type"] = normalize_source_type(
            item.get("source_type", "stated")
        )

        raw_evidence = item.get("evidence", [])

        if not isinstance(raw_evidence, list):
            raw_evidence = []

        evidence = normalize_evidence(raw_evidence)

        evidence_start_times = []
        evidence_end_times = []

        for evidence_item in raw_evidence:
            if not isinstance(evidence_item, dict):
                continue

            start = parse_timestamp(evidence_item.get("start_time"))
            end = parse_timestamp(evidence_item.get("end_time"))

            if start is not None:
                evidence_start_times.append(start)

            if end is not None:
                evidence_end_times.append(end)

        existing_start = parse_timestamp(item.get("start_time"))
        existing_end = parse_timestamp(item.get("end_time"))

        if existing_start is not None:
            item["start_time"] = existing_start
        elif evidence_start_times:
            item["start_time"] = min(evidence_start_times)
        elif evidence:
            item["start_time"] = min(
                entry["timestamp"] for entry in evidence
            )

        if existing_end is not None:
            item["end_time"] = existing_end
        elif evidence_end_times:
            item["end_time"] = max(evidence_end_times)
        elif evidence:
            item["end_time"] = max(
                entry["timestamp"] for entry in evidence
            )

        item["evidence"] = evidence

        item.pop("instruction_hindi", None)
        item.pop("temperature", None)
        item.pop("duration", None)

        raw_cues = item.get("traditional_cues", [])

        if not isinstance(raw_cues, list):
            raw_cues = []

        normalized_cues = []

        for cue in raw_cues:
            if not isinstance(cue, dict):
                continue

            normalized_cue = dict(cue)

            normalized_cue["source_type"] = normalize_source_type(
                normalized_cue.get("source_type", "stated")
            )

            if (
                normalized_cue.get("cue_type") in {
                    "colour", "texture", "consistency", "aroma", "sound"
                }
                and normalized_cue.get("source_type") in {
                    "stated", "observed", "inferred"
                }
                and isinstance(normalized_cue.get("description"), str)
            ):
                normalized_cues.append(normalized_cue)

        item["traditional_cues"] = normalized_cues

        item.setdefault("uncertain", False)
        normalized_steps.append(item)

    parsed["steps"] = normalized_steps

    normalized_conflicts = []

    for conflict in parsed.get("conflicts", []):
        if not isinstance(conflict, dict):
            continue

        item = dict(conflict)
        timestamp = parse_timestamp(item.get("timestamp"))

        if timestamp is not None:
            item["timestamp"] = timestamp

        normalized_conflicts.append(item)

    parsed["conflicts"] = normalized_conflicts

    parsed.setdefault("title", None)
    parsed.setdefault("language_detected", None)
    parsed.setdefault("temperature", None)
    parsed.setdefault("duration", None)
    parsed.setdefault("uncertain_fields", [])

    parsed["clarification_questions"] = (
        normalize_clarification_questions(
            parsed.get("clarification_questions", [])
        )
    )

    return parsed


class RecipeExtractionResult(BaseModel):
    """Validated structured output from the recipe extraction pipeline."""

    title: str | None = None
    language_detected: str | None = None
    temperature: str | None = None
    duration: str | None = None

    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[RecipeStep] = Field(default_factory=list)
    conflicts: list[ConflictFlag] = Field(default_factory=list)

    uncertain_fields: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)


class RecipeAgentPipeline:
    """Recipe extraction with Gemini, OpenAI and heuristic fallbacks."""

    def __init__(
        self,
        settings: Settings | None = None,
        agent_runner: Callable[[str], str] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._agent_runner = agent_runner

    def _run_strands_agent(self, prompt: str) -> str:
        """Run the primary Gemini model through Strands."""

        if self._agent_runner is not None:
            return self._agent_runner(prompt)

        if not self.settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        try:
            from strands import Agent
            from strands.models.gemini import GeminiModel
        except ImportError as exc:
            raise RuntimeError(
                "Strands Gemini provider is unavailable."
            ) from exc

        model = GeminiModel(
            client_args={"api_key": self.settings.gemini_api_key},
            model_id=self.settings.gemini_reasoning_model,
            params={
                "temperature": 0.1,
                "max_output_tokens": 8192,
            },
        )

        agent = Agent(
            model=model,
            system_prompt=SYSTEM_PROMPT,
        )

        return str(agent(prompt))

    def _run_openai_agent(self, prompt: str) -> str:
        """Run OpenAI as the secondary model."""

        if not self.settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured.")

        try:
            from openai import OpenAI
        except ImportError as exc:
            raise RuntimeError(
                "OpenAI SDK is not installed. Run pip install openai."
            ) from exc

        client = OpenAI(api_key=self.settings.openai_api_key)

        response = client.chat.completions.create(
            model=self.settings.openai_reasoning_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=8192,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content

        if not content:
            raise ValueError("OpenAI returned an empty response.")

        return content

    def _validate_model_output(
        self,
        raw_output: str,
    ) -> RecipeExtractionResult:
        """Parse, normalize and validate model-generated JSON."""

        cleaned_output = clean_json_output(raw_output)
        parsed = json.loads(cleaned_output)

        if not isinstance(parsed, dict):
            raise ValueError("Model output must be a JSON object.")

        parsed = normalize_recipe_output(parsed)

        return RecipeExtractionResult.model_validate(parsed)

    @staticmethod
    def _get_segment_text(segment: dict[str, Any]) -> str:
        """Read transcript text from commonly used segment field names."""

        for key in ("text", "transcript", "content", "transcription"):
            value = segment.get(key)

            if isinstance(value, str) and value.strip():
                return value.strip()

        return ""

    def _build_heuristic_result(
        self,
        segments: list[dict[str, Any]],
    ) -> RecipeExtractionResult:
        """
        Build conservative recipe steps from actual transcript segments.

        No ingredients, quantities, visual observations or timestamps
        are invented. Segments without both boundaries are skipped.
        """

        steps = []
        skipped_segments = 0

        for segment in segments:
            if not isinstance(segment, dict):
                skipped_segments += 1
                continue

            text = self._get_segment_text(segment)

            if not text:
                skipped_segments += 1
                continue

            start = parse_timestamp(
                segment.get("start_time", segment.get("start"))
            )
            end = parse_timestamp(
                segment.get("end_time", segment.get("end"))
            )

            # Do not create a step with fabricated time boundaries.
            if start is None or end is None or end < start:
                skipped_segments += 1
                continue

            steps.append(
                RecipeStep(
                    step_number=len(steps) + 1,
                    instruction=text,
                    traditional_cues=[],
                    start_time=start,
                    end_time=end,
                    source_type="stated",
                    evidence=[
                        {
                            "type": "audio",
                            "timestamp": start,
                            "excerpt": text,
                        }
                    ],
                    uncertain=True,
                )
            )

        questions = [
            "AI recipe extraction was unavailable. Please review the "
            "spoken steps and organize them into a complete recipe.",
            "Ingredients and quantities were not automatically extracted "
            "in fallback mode. Please verify them manually.",
            "Visual cooking cues were not generated in fallback mode.",
        ]

        if skipped_segments:
            questions.append(
                f"{skipped_segments} transcript segment(s) were skipped "
                "because their text or actual start/end timestamps "
                "were unavailable."
            )

        logger.warning(
            "Using heuristic recipe fallback. Generated %d steps; "
            "skipped %d segments.",
            len(steps),
            skipped_segments,
        )

        return RecipeExtractionResult(
            title=None,
            language_detected=None,
            temperature=None,
            duration=None,
            ingredients=[],
            steps=steps,
            conflicts=[],
            uncertain_fields=[
                "title",
                "ingredients",
                "quantities",
                "visual_cues",
                "temperature",
                "duration",
            ],
            clarification_questions=questions,
        )

    def extract_recipe(
        self,
        recipe_id: str,
        segments: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> RecipeExtractionResult:
        """Extract a recipe using Gemini, OpenAI, then heuristic fallback."""

        if not segments:
            raise ValueError(
                "Cannot extract recipe from empty transcript segments."
            )

        payload = {
            "recipe_id": recipe_id,
            "metadata": metadata or {},
            "transcript_segments": segments,
        }

        prompt = (
            "Extract a structured recipe from the following "
            "timestamped cooking transcript.\n"
            "Use supplied visual metadata where available. "
            "Never invent missing observations or timestamps.\n"
            "For each step, use actual transcript segment start_time "
            "and end_time as its boundaries.\n"
            "For evidence timestamp, use the segment start_time.\n"
            f"INPUT:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
        )

        # 1. Gemini primary
        try:
            raw_output = self._run_strands_agent(prompt)
            result = self._validate_model_output(raw_output)

            logger.info(
                "Recipe extraction succeeded using Gemini for %s",
                recipe_id,
            )
            return result

        except Exception:
            logger.exception(
                "Gemini recipe extraction failed for %s. "
                "Trying OpenAI fallback.",
                recipe_id,
            )

        # 2. OpenAI secondary
        try:
            raw_output = self._run_openai_agent(prompt)
            result = self._validate_model_output(raw_output)

            logger.info(
                "Recipe extraction succeeded using OpenAI for %s",
                recipe_id,
            )
            return result

        except Exception:
            logger.exception(
                "OpenAI recipe extraction failed for %s. "
                "Using heuristic fallback.",
                recipe_id,
            )

        # 3. Conservative heuristic fallback
        return self._build_heuristic_result(segments)
