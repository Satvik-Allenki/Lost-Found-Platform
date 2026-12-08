"""Agent 1: Image Understanding Agent (Gemini Vision + text fallback)."""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from pymongo.database import Database

from app.services.gemini_service import (
    GeminiNotConfiguredError,
    GeminiServiceError,
    extract_item_attributes,
)

logger = logging.getLogger(__name__)


def _log_workflow_event(
    db: Database,
    *,
    report_id: Any,
    report_type: str,
    stage: str,
    status: str,
    error_message: Optional[str] = None,
    retry_count: int = 0,
) -> None:
    db["workflow_logs"].insert_one(
        {
            "report_id": report_id,
            "report_type": report_type,
            "stage": stage,
            "status": status,
            "error_message": error_message,
            "retry_count": retry_count,
            "created_at": datetime.now(timezone.utc),
        }
    )


def _download_image_bytes(image_url: str) -> Optional[bytes]:
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(image_url)
            resp.raise_for_status()
            return resp.content
    except Exception as exc:
        logger.warning("Could not download image from %s: %s", image_url, exc)
        return None


def run_image_understanding(
    *,
    report_doc: dict[str, Any],
    report_type: str,
    db: Database,
    image_bytes: Optional[bytes] = None,
) -> Optional[dict[str, Any]]:
    """Run Agent 1 on a lost or found report and persist structured attributes in MongoDB."""
    collection_name = "lost_items" if report_type == "lost" else "found_items"
    report_oid = report_doc["_id"]

    resolved_bytes = image_bytes
    if resolved_bytes is None and report_doc.get("image_url"):
        resolved_bytes = _download_image_bytes(report_doc["image_url"])

    try:
        attributes = extract_item_attributes(
            item_name=report_doc["item_name"],
            category=report_doc["category"],
            color=report_doc["color"],
            brand=report_doc.get("brand"),
            description=report_doc["description"],
            distinctive_features=report_doc.get("distinctive_features"),
            image_bytes=resolved_bytes,
        )
        db[collection_name].update_one(
            {"_id": report_oid},
            {
                "$set": {
                    "extracted_attributes": attributes,
                    "workflow_status": "attributes_extracted",
                }
            },
        )
        _log_workflow_event(
            db,
            report_id=report_oid,
            report_type=report_type,
            stage="image_understanding",
            status="completed",
        )
        return attributes

    except GeminiNotConfiguredError as exc:
        logger.warning("Image Understanding skipped: %s", exc)
        db[collection_name].update_one(
            {"_id": report_oid},
            {"$set": {"workflow_status": "ai_pending_config"}},
        )
        _log_workflow_event(
            db,
            report_id=report_oid,
            report_type=report_type,
            stage="image_understanding",
            status="config_missing",
            error_message=str(exc),
        )
        return None

    except GeminiServiceError as exc:
        logger.error("Image Understanding failed for %s (%s): %s", report_oid, report_type, exc)
        db[collection_name].update_one(
            {"_id": report_oid},
            {"$set": {"workflow_status": "ai_failed"}},
        )
        _log_workflow_event(
            db,
            report_id=report_oid,
            report_type=report_type,
            stage="image_understanding",
            status="failed",
            error_message=str(exc),
        )
        return None

