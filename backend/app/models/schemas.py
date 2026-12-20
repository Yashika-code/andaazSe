from enum import Enum
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class JobStatus(str, Enum):
    PENDING_UPLOAD = "PENDING_UPLOAD"
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


SourceType = Literal["stated", "observed", "inferred"]
CueType = Literal["colour", "texture", "consistency", "aroma", "sound"]


class TraditionalCue(BaseModel):
    cue_type: CueType
    description: str
    source_type: SourceType


class StepEvidence(BaseModel):
    type: Literal["audio", "video"]
    timestamp: float = Field(..., ge=0)
    excerpt: str


class Ingredient(BaseModel):
    name: str
    quantity: str | None = None
    is_vague: bool = False
    source_type: SourceType
    evidence_timestamps: list[float] = Field(default_factory=list)
    uncertain: bool = False


class RecipeStep(BaseModel):
    step_number: int = Field(..., ge=1)
    instruction: str
    traditional_cues: list[TraditionalCue] = Field(default_factory=list)
    start_time: float = Field(..., ge=0)
    end_time: float = Field(..., ge=0)
    source_type: SourceType
    evidence: list[StepEvidence] = Field(default_factory=list)
    uncertain: bool = False


class ConflictFlag(BaseModel):
    timestamp: float = Field(..., ge=0)
    audio_claim: str
    video_observation: str
    description: str


class PresignUploadRequest(BaseModel):
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: str = Field(..., min_length=1)
    file_size_bytes: int | None = Field(default=None, gt=0)

    @field_validator("filename")
    @classmethod
    def validate_filename(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned or "/" in cleaned or "\\" in cleaned:
            raise ValueError("Invalid filename.")
        return cleaned


class PresignUploadResponse(BaseModel):
    recipe_id: str
    upload_url: str
    s3_key: str
    expires_in: int

class VideoURLRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=2048)

class UploadCompleteRequest(BaseModel):
    s3_key: str | None = None


class ProcessRecipeResponse(BaseModel):
    recipe_id: str
    status: JobStatus
    message: str


class ProcessingStatusResponse(BaseModel):
    recipe_id: str
    status: JobStatus
    updated_at: str
    error_message: str | None = None


class RecipeResponse(BaseModel):
    recipe_id: str
    status: JobStatus
    created_at: str
    updated_at: str
    video_s3_key: str
    video_url: str | None = None
    title: str | None = None
    introduction: str | None = None
    prep_time: str | None = None
    cook_time: str | None = None
    language_detected: str | None = None
    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[RecipeStep] = Field(default_factory=list)
    traditional_tips: list[str] = Field(default_factory=list)
    conflicts: list[ConflictFlag] = Field(default_factory=list)
    uncertain_fields: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    error_message: str | None = None


class RecipeSummary(BaseModel):
    recipe_id: str
    title: str | None = None
    status: JobStatus
    created_at: str
    language_detected: str | None = None


class RecipeListResponse(BaseModel):
    recipes: list[RecipeSummary]


class ErrorResponse(BaseModel):
    error: str
    detail: str

