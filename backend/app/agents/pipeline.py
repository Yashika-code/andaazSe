import json
import logging
from typing import Any, Callable
from pydantic import BaseModel, Field, ValidationError
from app.models.schemas import ConflictFlag, Ingredient, RecipeStep

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an expert culinary archivist for "Andaaz Se".
Your task is to convert Hindi/Hinglish cooking transcripts (with timestamps) into a structured, beginner-friendly recipe JSON.

STRICT ACCURACY RULES:
1. NEVER invent ingredient quantities, cooking durations, or temperatures.
2. NEVER convert vague expressions like "thoda sa", "andaaz se", or "swaad anusaar" into grams or millilitres. Preserve the original Hindi/Hinglish expression.
3. Distinguish explicitly stated information (source_type: "stated") from AI inference (source_type: "inferred").
4. If temperature or duration is not explicitly stated, set it to null and add it to uncertain_fields.
5. Preserve source timestamps and exact transcript excerpts in evidence.
6. Identify any contradictory instructions in conflicts.
7. If essential information is missing, add clear questions in clarification_questions.
8. Return ONLY valid JSON matching the RecipeExtractionResult schema."""


class RecipeExtractionResult(BaseModel):
    """Validated structured output from the Strands Agents pipeline."""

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
    """Orchestrates recipe extraction using Strands Agents."""

    def __init__(
        self,
        agent_runner: Callable[[str], str] | None = None,
    ) -> None:
        self._agent_runner = agent_runner

    def _run_strands_agent(self, prompt: str) -> str:
        if self._agent_runner is not None:
            return self._agent_runner(prompt)

        try:
            from strands import Agent
        except ImportError as exc:
            raise RuntimeError(
                "strands-agents is not installed. Install it with `pip install strands-agents`."
            ) from exc

        agent = Agent(system_prompt=SYSTEM_PROMPT)
        result = agent(prompt)
        return str(result)

    def extract_recipe(
        self,
        recipe_id: str,
        segments: list[dict[str, Any]],
        metadata: dict[str, Any] | None = None,
    ) -> RecipeExtractionResult:
        """Run Strands Agent on timestamped transcript segments and validate JSON output."""
        if not segments:
            raise ValueError("Cannot extract recipe from empty transcript segments.")

        payload = {
            "recipe_id": recipe_id,
            "metadata": metadata or {},
            "transcript_segments": segments,
        }
        prompt = (
            "Extract a structured recipe from the following timestamped cooking transcript.\n"
            f"INPUT:\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
        )

        raw_output = self._run_strands_agent(prompt)
        try:
            parsed = json.loads(raw_output)
            return RecipeExtractionResult.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.exception("Strands Agent returned invalid recipe JSON for %s", recipe_id)
            raise ValueError(f"Invalid recipe extraction output: {exc}") from exc

