"""Agent 4: Recovery Coordination Agent."""

from datetime import datetime, timezone
from typing import Any, Optional

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.services.notification_service import notify_user
from app.utils.mongo import parse_object_id

CAMPUS_HANDOVER_DESKS = {
    "library": "Main Library Front Security & Lost-and-Found Desk",
    "union": "Student Union Information & Lost-and-Found Desk",
    "science": "Science & Engineering Hall Reception Desk",
    "cafeteria": "Central Cafeteria Campus Security Kiosk",
    "sports": "Sports Complex Front Desk",
    "dorm": "North Dormitory Residential Security Office",
}
DEFAULT_HANDOVER_LOCATION = "Campus Security & Lost-and-Found Central Desk (Student Union)"


def suggest_handover_location(found_location: str) -> str:
    """Select a safe staffed campus handover desk based on where the item was found."""
    low = (found_location or "").lower()
    for keyword, desk in CAMPUS_HANDOVER_DESKS.items():
        if keyword in low:
            return desk
    return DEFAULT_HANDOVER_LOCATION


def initiate_recovery_for_match(match_id: str, db: Database) -> dict[str, Any]:
    """Create a recovery coordination record and notify both owner and finder."""
    match_oid = parse_object_id(match_id, "match_id")
    existing = db["recoveries"].find_one({"match_id": match_oid})
    if existing:
        return existing

    match_doc = db["matches"].find_one({"_id": match_oid})
    if not match_doc:
        raise ValueError(f"Match {match_id} not found.")

    lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
    found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
    if not lost_doc or not found_doc:
        raise ValueError("Lost or found item referenced by match not found.")

    handover_location = suggest_handover_location(found_doc.get("location", ""))
    recovery_doc: dict[str, Any] = {
        "match_id": match_oid,
        "owner_id": lost_doc["user_id"],
        "finder_id": found_doc["finder_id"],
        "handover_location": handover_location,
        "owner_confirmation": False,
        "finder_confirmation": False,
        "recovery_status": "pending_handover",
        "recovered_at": None,
        "created_at": datetime.now(timezone.utc),
    }

    try:
        res = db["recoveries"].insert_one(recovery_doc)
        recovery_doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        dup = db["recoveries"].find_one({"match_id": match_oid})
        if dup:
            return dup
        raise

    db["lost_items"].update_one({"_id": lost_doc["_id"]}, {"$set": {"status": "recovering"}})
    db["found_items"].update_one({"_id": found_doc["_id"]}, {"$set": {"status": "recovering"}})

    notify_user(
        db,
        user_id=lost_doc["user_id"],
        message=(
            f"Ownership verified for '{lost_doc['item_name']}'! Please coordinate handover at "
            f"{handover_location} and confirm once received."
        ),
        notification_type="recovery_initiated",
        reference_id=match_id,
        email_subject="Lost & Found Detective: Ownership Verified - Ready for Handover",
    )
    notify_user(
        db,
        user_id=found_doc["finder_id"],
        message=(
            f"The rightful owner of '{found_doc['item_name']}' has been verified! Please meet or "
            f"drop off the item at {handover_location} and confirm handover."
        ),
        notification_type="recovery_initiated",
        reference_id=match_id,
        email_subject="Lost & Found Detective: Owner Verified - Handover Coordination",
    )

    return recovery_doc


def confirm_handover_for_match(
    *,
    match_id: str,
    user_id: str,
    user_role: str,
    db: Database,
    handover_location: Optional[str] = None,
) -> dict[str, Any]:
    """Record handover confirmation from owner, finder, or admin override."""
    match_oid = parse_object_id(match_id, "match_id")
    rec = db["recoveries"].find_one({"match_id": match_oid})
    if not rec:
        raise ValueError(f"Recovery record for match {match_id} not found.")

    is_owner = str(rec["owner_id"]) == user_id
    is_finder = str(rec["finder_id"]) == user_id
    is_admin = user_role == "admin"

    if not (is_owner or is_finder or is_admin):
        raise PermissionError("You are not authorized to confirm this handover.")

    owner_conf = rec["owner_confirmation"] or is_owner
    finder_conf = rec["finder_confirmation"] or is_finder

    updates: dict[str, Any] = {
        "owner_confirmation": owner_conf,
        "finder_confirmation": finder_conf,
    }
    if handover_location and handover_location.strip():
        updates["handover_location"] = handover_location.strip()

    now = datetime.now(timezone.utc)
    if (owner_conf and finder_conf) or is_admin:
        updates["recovery_status"] = "recovered"
        updates["recovered_at"] = now
    elif owner_conf:
        updates["recovery_status"] = "owner_confirmed"
    elif finder_conf:
        updates["recovery_status"] = "finder_confirmed"

    db["recoveries"].update_one({"_id": rec["_id"]}, {"$set": updates})
    updated = db["recoveries"].find_one({"_id": rec["_id"]}) or rec

    if updated["recovery_status"] == "recovered":
        match_doc = db["matches"].find_one({"_id": match_oid})
        db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "recovered"}})
        if match_doc:
            db["lost_items"].update_one(
                {"_id": match_doc["lost_item_id"]},
                {"$set": {"status": "recovered", "workflow_status": "recovered"}},
            )
            db["found_items"].update_one(
                {"_id": match_doc["found_item_id"]},
                {"$set": {"status": "recovered", "workflow_status": "recovered"}},
            )
        notify_user(
            db,
            user_id=rec["owner_id"],
            message="Item handover confirmed! Your recovery case is now marked as recovered.",
            notification_type="recovery_completed",
            reference_id=match_id,
            email_subject="Lost & Found Detective: Item Recovered",
        )
        notify_user(
            db,
            user_id=rec["finder_id"],
            message="Item handover confirmed! Thank you for helping return the item.",
            notification_type="recovery_completed",
            reference_id=match_id,
            email_subject="Lost & Found Detective: Recovery Complete",
        )

    return updated

