from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    gemini_api_key: str | None = None
    gemini_reasoning_model: str = "gemini-3.5-flash-lite"    
    gemini_transcription_model: str = "gemini-3.5-transcribe"
    gemini_enabled: bool = False

    openai_api_key: str | None = None
    openai_reasoning_model: str = "gpt-4o-mini"

    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None

    app_name: str = "andaaz-se-api"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:3000"

    aws_region: str = "ap-south-1"
    s3_bucket_name: str = "andaaz-se-videos-dev"
    dynamodb_table_name: str = "AndaazSeRecipes"
    presign_expiry_seconds: int = 900

    max_upload_size_mb: int = 200
    allowed_video_types: tuple[str, ...] = (
        "video/mp4",
        "video/quicktime",
        "video/webm",
        "video/x-msvideo",
    )

    use_in_memory_store: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

