import logging
from datetime import datetime, timezone
from typing import Any
import boto3
from botocore.exceptions import BotoCoreError, ClientError
from app.config import Settings
from app.models.schemas import JobStatus
from decimal import Decimal

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def _to_dynamodb_compatible(value):
    """Convert Python floats recursively to DynamoDB-compatible Decimal."""
    if isinstance(value, float):
        return Decimal(str(value))

    if isinstance(value, dict):
        return {
            key: _to_dynamodb_compatible(val)
            for key, val in value.items()
        }

    if isinstance(value, list):
        return [_to_dynamodb_compatible(item) for item in value]

    if isinstance(value, tuple):
        return [_to_dynamodb_compatible(item) for item in value]

    return value

class DynamoDBService:
    """Manages AndaazSeRecipes persistence in DynamoDB or in-memory store for local dev."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._table = None
        self._memory_store: dict[str, dict[str, Any]] = {}

    @property
    def table(self):
        if self._table is None:
            resource = boto3.resource(
                "dynamodb",
                region_name=self.settings.aws_region,
                aws_access_key_id=self.settings.aws_access_key_id,
                aws_secret_access_key=self.settings.aws_secret_access_key,
            )
            self._table = resource.Table(self.settings.dynamodb_table_name)
        return self._table

    def create_recipe_job(self, recipe_id: str, video_s3_key: str) -> dict[str, Any]:
        now = _utc_now_iso()
        item: dict[str, Any] = {
            "recipe_id": recipe_id,
            "status": JobStatus.PENDING_UPLOAD.value,
            "created_at": now,
            "updated_at": now,
            "video_s3_key": video_s3_key,
            "title": None,
            "language_detected": None,
            "ingredients": [],
            "steps": [],
            "conflicts": [],
            "uncertain_fields": [],
            "error_message": None,
        }
        if self.settings.use_in_memory_store:
            self._memory_store[recipe_id] = item
            return item

        try:
            self.table.put_item(Item=item)
            return item
        except (BotoCoreError, ClientError) as exc:
            logger.exception("DynamoDB put_item failed")
            raise RuntimeError(f"Database write failed: {exc}") from exc

    def get_recipe(self, recipe_id: str) -> dict[str, Any] | None:
        if self.settings.use_in_memory_store:
            return self._memory_store.get(recipe_id)

        try:
            resp = self.table.get_item(Key={"recipe_id": recipe_id})
            return resp.get("Item")
        except (BotoCoreError, ClientError) as exc:
            logger.exception("DynamoDB get_item failed")
            raise RuntimeError(f"Database read failed: {exc}") from exc

    def update_status(
        self,
        recipe_id: str,
        status: JobStatus,
        error_message: str | None = None,
    ) -> dict[str, Any] | None:
        now = _utc_now_iso()
        if self.settings.use_in_memory_store:
            item = self._memory_store.get(recipe_id)
            if not item:
                return None
            item["status"] = status.value
            item["updated_at"] = now
            item["error_message"] = error_message
            return item

        try:
            resp = self.table.update_item(
                Key={"recipe_id": recipe_id},
                UpdateExpression="SET #s = :s, updated_at = :u, error_message = :e",
                ConditionExpression="attribute_exists(recipe_id)",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":s": status.value,
                    ":u": now,
                    ":e": error_message,
                },
                ReturnValues="ALL_NEW",
            )
            return resp.get("Attributes")
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return None
            logger.exception("DynamoDB update_item failed")
            raise RuntimeError(f"Database update failed: {exc}") from exc
        except BotoCoreError as exc:
            logger.exception("DynamoDB update_item failed")
            raise RuntimeError(f"Database update failed: {exc}") from exc

    
    def try_acquire_processing_lock(self, recipe_id: str) -> bool:
        """Atomically transition eligible recipes to PROCESSING."""
        now = _utc_now_iso()

        retryable_statuses = (
            JobStatus.UPLOADED.value,
            JobStatus.PENDING_UPLOAD.value,
            JobStatus.FAILED.value,
    )

        if self.settings.use_in_memory_store:
            item = self._memory_store.get(recipe_id)

            if not item or item["status"] not in retryable_statuses:
                return False

            item["status"] = JobStatus.PROCESSING.value
            item["updated_at"] = now
            item["error_message"] = None
            return True

        try:
            self.table.update_item(
                Key={"recipe_id": recipe_id},
                UpdateExpression="SET #s = :proc, updated_at = :u, error_message = :e",
                ConditionExpression=(
                    "attribute_exists(recipe_id) AND "
                    "(#s = :uploaded OR #s = :pending OR #s = :failed)"
                ),
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={
                ":proc": JobStatus.PROCESSING.value,
                ":uploaded": JobStatus.UPLOADED.value,
                ":pending": JobStatus.PENDING_UPLOAD.value,
                ":failed": JobStatus.FAILED.value,
                ":u": now,
                ":e": None,
            },
        )
            return True

        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
                return False

            logger.exception("DynamoDB processing lock failed")
            raise RuntimeError(f"Database lock failed: {exc}") from exc

        except BotoCoreError as exc:
            logger.exception("DynamoDB processing lock failed")
            raise RuntimeError(f"Database lock failed: {exc}") from exc

    def list_recipes(self) -> list[dict[str, Any]]:
        if self.settings.use_in_memory_store:
            items = list(self._memory_store.values())
            items.sort(key=lambda x: x["created_at"], reverse=True)
            return items

        try:
            resp = self.table.scan()
            items = resp.get("Items", [])
            items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
            return items
        except (BotoCoreError, ClientError) as exc:
            logger.exception("DynamoDB scan failed")
            raise RuntimeError(f"Database scan failed: {exc}") from exc

    def delete_recipe(self, recipe_id: str) -> bool:
        if self.settings.use_in_memory_store:
            return self._memory_store.pop(recipe_id, None) is not None

        try:
            resp = self.table.delete_item(
                Key={"recipe_id": recipe_id},
                ReturnValues="ALL_OLD",
            )
            return "Attributes" in resp
        except (BotoCoreError, ClientError) as exc:
            logger.exception("DynamoDB delete_item failed")
            raise RuntimeError(f"Database delete failed: {exc}") from exc

    def update_transcription_metadata(
        self,
        recipe_id: str,
        transcription_job_name: str,
        transcription_status: str,
        transcript_segments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any] | None:
        now = _utc_now_iso()
        if self.settings.use_in_memory_store:
            item = self._memory_store.get(recipe_id)
            if not item:
                return None
            item["transcription_job_name"] = transcription_job_name
            item["transcription_status"] = transcription_status
            if transcript_segments is not None:
                item["transcript_segments"] = transcript_segments
            item["updated_at"] = now
            return item

        try:
            update_expr = (
                "SET transcription_job_name = :j, transcription_status = :ts, updated_at = :u"
            )
            expr_values: dict[str, Any] = {
                ":j": transcription_job_name,
                ":ts": transcription_status,
                ":u": now,
            }
            if transcript_segments is not None:
                update_expr += ", transcript_segments = :seg"
                expr_values[":seg"] = _to_dynamodb_compatible(transcript_segments)

            resp = self.table.update_item(
                Key={"recipe_id": recipe_id},
                UpdateExpression=update_expr,
                ConditionExpression="attribute_exists(recipe_id)",
                ExpressionAttributeValues=expr_values,
                ReturnValues="ALL_NEW",
            )
            return resp.get("Attributes")
        except (BotoCoreError, ClientError) as exc:
            logger.exception("DynamoDB update_transcription_metadata failed")
            raise RuntimeError(f"Database update failed: {exc}") from exc

    def save_generated_recipe(
        self,
        recipe_id: str,
        recipe_data: dict[str, Any],
    ) -> dict[str, Any] | None:
        now = _utc_now_iso()
        if self.settings.use_in_memory_store:
            item = self._memory_store.get(recipe_id)
            if not item:
                return None
            item.update(recipe_data)
            item["status"] = JobStatus.COMPLETED.value
            item["updated_at"] = now
            return item

        try:
            resp = self.table.update_item(
                Key={"recipe_id": recipe_id},
                UpdateExpression=(
                    "SET #s = :s, updated_at = :u, title = :t, introduction = :intro, "
                    "prep_time = :pt, cook_time = :ct, language_detected = :lang, "
                    "ingredients = :ing, steps = :st, traditional_tips = :tips, "
                    "conflicts = :conf, uncertain_fields = :unc, clarification_questions = :cq"
                ),
                ConditionExpression="attribute_exists(recipe_id)",
                ExpressionAttributeNames={"#s": "status"},
                
        ExpressionAttributeValues=_to_dynamodb_compatible({
            ":s": JobStatus.COMPLETED.value,
            ":u": now,
            ":t": recipe_data.get("title"),
            ":intro": recipe_data.get("introduction"),
            ":pt": recipe_data.get("prep_time"),
            ":ct": recipe_data.get("cook_time"),
            ":lang": recipe_data.get("language_detected"),
            ":ing": recipe_data.get("ingredients", []),
            ":st": recipe_data.get("steps", []),
            ":tips": recipe_data.get("traditional_tips", []),
            ":conf": recipe_data.get("conflicts", []),
            ":unc": recipe_data.get("uncertain_fields", []),
            ":cq": recipe_data.get("clarification_questions", []),
            }
        ),
                ReturnValues="ALL_NEW",
            )
            return resp.get("Attributes")
        except (BotoCoreError, ClientError) as exc:
            logger.exception("DynamoDB save_generated_recipe failed")
            raise RuntimeError(f"Database save failed: {exc}") from exc

