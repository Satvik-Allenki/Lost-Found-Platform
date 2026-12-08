"""Controller logic for lost and found item reports."""

import math
import re
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import HTTPException, UploadFile, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.agents.image_agent import run_image_understanding
from app.agents.supervisor import run_report_workflow
from app.schemas.items import (
    FoundItemResponse,
    LostItemResponse,
    PaginatedFoundItemsResponse,
    PaginatedLostItemsResponse,
)
from app.services.cloudinary_service import upload_item_image
from app.utils.image_validator import validate_image_upload
from app.utils.mongo import parse_object_id, serialize_doc


def _parse_iso_datetime(value: str, field_name: str) -> datetime:
    try:
        normalized = value.strip()
        if normalized.endswith("Z"):
            normalized = normalized[:-1] + "+00:00"
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid ISO-8601 datetime format for '{field_name}'.",
        ) from exc


def _sanitize_item_doc(
    doc: dict[str, Any],
    current_user: dict[str, Any],
    owner_field: str,
) -> dict[str, Any]:
    """Serialize item document and strip private fields unless requester is owner or admin."""
    serialized = serialize_doc(doc)
    serialized.pop("embedding", None)
    is_owner = serialized.get(owner_field) == current_user["id"]
    is_admin = current_user.get("role") == "admin"
    if not (is_owner or is_admin):
        serialized["private_features"] = None
    return serialized


def _ensure_not_duplicate_report(
    collection_name: str,
    owner_field: str,
    owner_oid: Any,
    item_name: str,
    category: str,
    location: str,
    event_dt: datetime,
    db: Database,
) -> None:
    existing = db[collection_name].find_one(
        {
            owner_field: owner_oid,
            "item_name": {"$regex": f"^{re.escape(item_name.strip())}$", "$options": "i"},
            "category": category.strip(),
            "location": location.strip(),
            "status": {"$ne": "closed"},
        }
    )
    if existing:
        existing_dt = existing.get("lost_at") or existing.get("found_at")
        if existing_dt is not None:
            if existing_dt.tzinfo is None:
                existing_dt = existing_dt.replace(tzinfo=timezone.utc)
            if abs((existing_dt - event_dt).total_seconds()) < 300:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A duplicate active report for this item already exists.",
                )


async def create_lost_item(
    *,
    item_name: str,
    category: str,
    description: str,
    color: str,
    brand: Optional[str],
    location: str,
    lost_at: str,
    private_features: str,
    image: Optional[UploadFile],
    current_user: dict[str, Any],
    db: Database,
) -> LostItemResponse:
    """Create a lost item report, optionally upload image to Cloudinary, and store in MongoDB."""
    lost_dt = _parse_iso_datetime(lost_at, "lost_at")
    owner_oid = parse_object_id(current_user["id"], "user_id")

    _ensure_not_duplicate_report(
        "lost_items",
        "user_id",
        owner_oid,
        item_name,
        category,
        location,
        lost_dt,
        db,
    )

    image_url: Optional[str] = None
    image_bytes: Optional[bytes] = None
    if image is not None and image.filename:
        image_bytes = await validate_image_upload(image)
        image_url = upload_item_image(image_bytes, folder="lost-found-detective/lost")

    now = datetime.now(timezone.utc)
    doc: dict[str, Any] = {
        "user_id": owner_oid,
        "item_name": item_name.strip(),
        "category": category.strip(),
        "description": description.strip(),
        "color": color.strip(),
        "brand": brand.strip() if brand and brand.strip() else None,
        "image_url": image_url,
        "location": location.strip(),
        "lost_at": lost_dt,
        "private_features": private_features.strip(),
        "extracted_attributes": None,
        "embedding": None,
        "status": "active",
        "workflow_status": "pending_ai",
        "created_at": now,
    }
    result = db["lost_items"].insert_one(doc)
    doc["_id"] = result.inserted_id

    run_report_workflow(
        report_id=str(doc["_id"]),
        report_type="lost",
        db=db,
        image_bytes=image_bytes,
    )
    refreshed = db["lost_items"].find_one({"_id": doc["_id"]}) or doc
    return LostItemResponse(**_sanitize_item_doc(refreshed, current_user, "user_id"))


def list_lost_items(
    *,
    page: int,
    limit: int,
    category: Optional[str],
    status_filter: Optional[str],
    mine_only: bool,
    current_user: dict[str, Any],
    db: Database,
) -> PaginatedLostItemsResponse:
    """List lost item reports with pagination and privacy filtering."""
    query: dict[str, Any] = {}
    if category:
        query["category"] = category.strip()
    if status_filter:
        query["status"] = status_filter.strip()
    if mine_only:
        query["user_id"] = parse_object_id(current_user["id"], "user_id")

    total = db["lost_items"].count_documents(query)
    skip = (page - 1) * limit
    cursor = (
        db["lost_items"]
        .find(query)
        .sort("created_at", DESCENDING)
        .skip(skip)
        .limit(limit)
    )
    items = [
        LostItemResponse(**_sanitize_item_doc(doc, current_user, "user_id"))
        for doc in cursor
    ]
    pages = math.ceil(total / limit) if total > 0 else 1
    return PaginatedLostItemsResponse(items=items, total=total, page=page, limit=limit, pages=pages)


def get_lost_item(item_id: str, current_user: dict[str, Any], db: Database) -> LostItemResponse:
    """Get a single lost item report by ID."""
    oid = parse_object_id(item_id, "lost_item_id")
    doc = db["lost_items"].find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost item report not found.")
    return LostItemResponse(**_sanitize_item_doc(doc, current_user, "user_id"))


async def update_lost_item(
    *,
    item_id: str,
    item_name: Optional[str],
    category: Optional[str],
    description: Optional[str],
    color: Optional[str],
    brand: Optional[str],
    location: Optional[str],
    lost_at: Optional[str],
    private_features: Optional[str],
    image: Optional[UploadFile],
    current_user: dict[str, Any],
    db: Database,
) -> LostItemResponse:
    """Update a lost item report (owner or admin only)."""
    oid = parse_object_id(item_id, "lost_item_id")
    existing = db["lost_items"].find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost item report not found.")

    if str(existing["user_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this lost item report.",
        )

    updates: dict[str, Any] = {}
    if item_name is not None:
        updates["item_name"] = item_name.strip()
    if category is not None:
        updates["category"] = category.strip()
    if description is not None:
        updates["description"] = description.strip()
    if color is not None:
        updates["color"] = color.strip()
    if brand is not None:
        updates["brand"] = brand.strip() or None
    if location is not None:
        updates["location"] = location.strip()
    if lost_at is not None:
        updates["lost_at"] = _parse_iso_datetime(lost_at, "lost_at")
    if private_features is not None:
        updates["private_features"] = private_features.strip()
    if image is not None and image.filename:
        image_bytes = await validate_image_upload(image)
        updates["image_url"] = upload_item_image(image_bytes, folder="lost-found-detective/lost")

    if updates:
        db["lost_items"].update_one({"_id": oid}, {"$set": updates})

    updated = db["lost_items"].find_one({"_id": oid}) or existing
    return LostItemResponse(**_sanitize_item_doc(updated, current_user, "user_id"))


def delete_lost_item(item_id: str, current_user: dict[str, Any], db: Database) -> dict[str, Any]:
    """Delete a lost item report (owner or admin only)."""
    oid = parse_object_id(item_id, "lost_item_id")
    existing = db["lost_items"].find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost item report not found.")

    if str(existing["user_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this lost item report.",
        )

    db["lost_items"].delete_one({"_id": oid})
    return {"deleted": True, "id": item_id}


async def create_found_item(
    *,
    item_name: str,
    category: str,
    description: str,
    color: str,
    brand: Optional[str],
    location: str,
    found_at: str,
    distinctive_features: Optional[str],
    private_features: str,
    image: UploadFile,
    current_user: dict[str, Any],
    db: Database,
) -> FoundItemResponse:
    """Create a found item report, validate and upload image to Cloudinary, and store in MongoDB."""
    found_dt = _parse_iso_datetime(found_at, "found_at")
    finder_oid = parse_object_id(current_user["id"], "finder_id")

    _ensure_not_duplicate_report(
        "found_items",
        "finder_id",
        finder_oid,
        item_name,
        category,
        location,
        found_dt,
        db,
    )

    image_bytes = await validate_image_upload(image)
    image_url = upload_item_image(image_bytes, folder="lost-found-detective/found")

    now = datetime.now(timezone.utc)
    doc: dict[str, Any] = {
        "finder_id": finder_oid,
        "item_name": item_name.strip(),
        "category": category.strip(),
        "description": description.strip(),
        "color": color.strip(),
        "brand": brand.strip() if brand and brand.strip() else None,
        "image_url": image_url,
        "location": location.strip(),
        "found_at": found_dt,
        "distinctive_features": (
            distinctive_features.strip() if distinctive_features and distinctive_features.strip() else None
        ),
        "private_features": private_features.strip(),
        "extracted_attributes": None,
        "embedding": None,
        "status": "active",
        "workflow_status": "pending_ai",
        "created_at": now,
    }
    result = db["found_items"].insert_one(doc)
    doc["_id"] = result.inserted_id

    run_report_workflow(
        report_id=str(doc["_id"]),
        report_type="found",
        db=db,
        image_bytes=image_bytes,
    )
    refreshed = db["found_items"].find_one({"_id": doc["_id"]}) or doc
    return FoundItemResponse(**_sanitize_item_doc(refreshed, current_user, "finder_id"))


def list_found_items(
    *,
    page: int,
    limit: int,
    category: Optional[str],
    status_filter: Optional[str],
    mine_only: bool,
    current_user: dict[str, Any],
    db: Database,
) -> PaginatedFoundItemsResponse:
    """List found item reports with pagination and privacy filtering."""
    query: dict[str, Any] = {}
    if category:
        query["category"] = category.strip()
    if status_filter:
        query["status"] = status_filter.strip()
    if mine_only:
        query["finder_id"] = parse_object_id(current_user["id"], "finder_id")

    total = db["found_items"].count_documents(query)
    skip = (page - 1) * limit
    cursor = (
        db["found_items"]
        .find(query)
        .sort("created_at", DESCENDING)
        .skip(skip)
        .limit(limit)
    )
    items = [
        FoundItemResponse(**_sanitize_item_doc(doc, current_user, "finder_id"))
        for doc in cursor
    ]
    pages = math.ceil(total / limit) if total > 0 else 1
    return PaginatedFoundItemsResponse(items=items, total=total, page=page, limit=limit, pages=pages)


def get_found_item(item_id: str, current_user: dict[str, Any], db: Database) -> FoundItemResponse:
    """Get a single found item report by ID."""
    oid = parse_object_id(item_id, "found_item_id")
    doc = db["found_items"].find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Found item report not found.")
    return FoundItemResponse(**_sanitize_item_doc(doc, current_user, "finder_id"))


async def update_found_item(
    *,
    item_id: str,
    item_name: Optional[str],
    category: Optional[str],
    description: Optional[str],
    color: Optional[str],
    brand: Optional[str],
    location: Optional[str],
    found_at: Optional[str],
    distinctive_features: Optional[str],
    private_features: Optional[str],
    image: Optional[UploadFile],
    current_user: dict[str, Any],
    db: Database,
) -> FoundItemResponse:
    """Update a found item report (finder or admin only)."""
    oid = parse_object_id(item_id, "found_item_id")
    existing = db["found_items"].find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Found item report not found.")

    if str(existing["finder_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to update this found item report.",
        )

    updates: dict[str, Any] = {}
    if item_name is not None:
        updates["item_name"] = item_name.strip()
    if category is not None:
        updates["category"] = category.strip()
    if description is not None:
        updates["description"] = description.strip()
    if color is not None:
        updates["color"] = color.strip()
    if brand is not None:
        updates["brand"] = brand.strip() or None
    if location is not None:
        updates["location"] = location.strip()
    if found_at is not None:
        updates["found_at"] = _parse_iso_datetime(found_at, "found_at")
    if distinctive_features is not None:
        updates["distinctive_features"] = distinctive_features.strip() or None
    if private_features is not None:
        updates["private_features"] = private_features.strip()
    if image is not None and image.filename:
        image_bytes = await validate_image_upload(image)
        updates["image_url"] = upload_item_image(image_bytes, folder="lost-found-detective/found")

    if updates:
        db["found_items"].update_one({"_id": oid}, {"$set": updates})

    updated = db["found_items"].find_one({"_id": oid}) or existing
    return FoundItemResponse(**_sanitize_item_doc(updated, current_user, "finder_id"))


def delete_found_item(item_id: str, current_user: dict[str, Any], db: Database) -> dict[str, Any]:
    """Delete a found item report (finder or admin only)."""
    oid = parse_object_id(item_id, "found_item_id")
    existing = db["found_items"].find_one({"_id": oid})
    if not existing:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Found item report not found.")

    if str(existing["finder_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to delete this found item report.",
        )

    db["found_items"].delete_one({"_id": oid})
    return {"deleted": True, "id": item_id}


def analyze_lost_item(item_id: str, current_user: dict[str, Any], db: Database) -> LostItemResponse:
    """Re-run Image Understanding Agent on an existing lost item report."""
    oid = parse_object_id(item_id, "lost_item_id")
    doc = db["lost_items"].find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lost item report not found.")
    if str(doc["user_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to analyze this lost item report.",
        )

    run_image_understanding(report_doc=doc, report_type="lost", db=db)
    refreshed = db["lost_items"].find_one({"_id": oid}) or doc
    return LostItemResponse(**_sanitize_item_doc(refreshed, current_user, "user_id"))


def analyze_found_item(item_id: str, current_user: dict[str, Any], db: Database) -> FoundItemResponse:
    """Re-run Image Understanding Agent on an existing found item report."""
    oid = parse_object_id(item_id, "found_item_id")
    doc = db["found_items"].find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Found item report not found.")
    if str(doc["finder_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to analyze this found item report.",
        )

    run_image_understanding(report_doc=doc, report_type="found", db=db)
    refreshed = db["found_items"].find_one({"_id": oid}) or doc
    return FoundItemResponse(**_sanitize_item_doc(refreshed, current_user, "finder_id"))
