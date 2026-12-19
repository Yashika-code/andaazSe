import logging
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from app.config import Settings

logger = logging.getLogger(__name__)


class S3Service:
    """Handles S3 presigned URL generation without hardcoding credentials."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("s3", region_name=self.settings.aws_region)
        return self._client

    def generate_presigned_put_url(self, s3_key: str, content_type: str) -> str:
        if self.settings.use_in_memory_store:
            return (
                f"https://{self.settings.s3_bucket_name}.s3."
                f"{self.settings.aws_region}.amazonaws.com/{s3_key}?mock-presign=true"
            )
        try:
            return self.client.generate_presigned_url(
                ClientMethod="put_object",
                Params={
                    "Bucket": self.settings.s3_bucket_name,
                    "Key": s3_key,
                    "ContentType": content_type,
                },
                ExpiresIn=self.settings.presign_expiry_seconds,
            )
        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to generate S3 presigned PUT URL")
            raise RuntimeError(f"S3 presign failed: {exc}") from exc

    def generate_presigned_get_url(self, s3_key: str) -> str | None:
        if self.settings.use_in_memory_store:
            return None
        try:
            return self.client.generate_presigned_url(
                ClientMethod="get_object",
                Params={
                    "Bucket": self.settings.s3_bucket_name,
                    "Key": s3_key,
                },
                ExpiresIn=self.settings.presign_expiry_seconds,
            )
        except (BotoCoreError, ClientError) as exc:
            logger.warning("Failed to generate S3 presigned GET URL: %s", exc)
            return None

