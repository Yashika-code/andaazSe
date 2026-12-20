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
            logger.exception("Failed to generate S3 presigned GET URL for key=%s", s3_key)
            raise RuntimeError(f"S3 presign GET failed: {exc}") from exc


    def upload_file(
        self,
        local_path: str,
        s3_key: str,
        content_type: str = "video/mp4",
    ) -> None:
        """Upload a downloaded video file to the private S3 bucket."""
        if self.settings.use_in_memory_store:
            raise RuntimeError("S3 upload is disabled in in-memory mode.")

        try:
            self.client.upload_file(
                Filename=local_path,
                Bucket=self.settings.s3_bucket_name,
                Key=s3_key,
                ExtraArgs={"ContentType": content_type},
            )
            logger.info("Uploaded video to S3: %s", s3_key)

        except (BotoCoreError, ClientError) as exc:
            logger.exception("Failed to upload video to S3")
            raise RuntimeError(f"S3 upload failed: {exc}") from exc

    def verify_object_exists(self, s3_key: str) -> bool:
        """Verify that an uploaded S3 object exists using head_object."""
        if self.settings.use_in_memory_store:
            return True
        try:
            self.client.head_object(Bucket=self.settings.s3_bucket_name, Key=s3_key)
            return True
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code in ("403", "AccessDenied"):
                logger.exception("S3 permission denied for key=%s", s3_key)
                raise RuntimeError(
                    "S3 permission denied while verifying object (check s3:GetObject and s3:ListBucket)."
                ) from exc
            if code in ("404", "NoSuchKey", "NotFound"):
                return False
            logger.exception("S3 head_object failed for key=%s", s3_key)
            raise RuntimeError(f"S3 verification failed: {exc}") from exc
        except BotoCoreError as exc:
            logger.exception("S3 head_object failed for key=%s", s3_key)
            raise RuntimeError(f"S3 verification failed: {exc}") from exc

