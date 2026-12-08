"""MongoDB ObjectId and document serialization utilities."""

from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import HTTPException, status


def parse_object_id(value: str, field_name: str = "id") -> ObjectId:
    """Validate and convert a string to a BSON ObjectId."""
    try:
        return ObjectId(value)
    except (InvalidId, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid {field_name} format.",
        ) from exc


def serialize_value(value: Any) -> Any:
    """Recursively convert BSON/datetime objects into JSON-serializable values."""
    if isinstance(value, ObjectId):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {k: serialize_value(v) for k, v in value.items()}
    return value


def serialize_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Serialize a MongoDB document, mapping `_id` to string `id`."""
    serialized = serialize_value(doc)
    if "_id" in serialized:
        serialized["id"] = serialized.pop("_id")
    return serialized

