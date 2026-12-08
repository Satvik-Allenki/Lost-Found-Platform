"""Controller logic for lost/found matches."""

from typing import Any

from fastapi import HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.agents.matching_agent import run_matching_for_report
from app.schemas.matches import MatchItemSummary, MatchResponse, MatchTriggerRequest
from app.utils.mongo import parse_object_id, serialize_doc


def _build_item_summary(doc: dict[str, Any] | None, time_field: str) -> MatchItemSummary | None:
    if not doc:
        return None
    s = serialize_doc(doc)
    return MatchItemSummary(
        id=s["id"],
        item_name=s["item_name"],
        category=s["category"],
        color=s["color"],
        brand=s.get("brand"),
        description=s["description"],
        image_url=s.get("image_url"),
        location=s["location"],
        event_time=doc[time_field],
        status=s.get("status", "active"),
    )


def _format_match(match_doc: dict[str, Any], db: Database) -> MatchResponse:
    s = serialize_doc(match_doc)
    lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
    found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
    return MatchResponse(
        id=s["id"],
        lost_item_id=s["lost_item_id"],
        found_item_id=s["found_item_id"],
        image_score=s["image_score"],
        text_score=s["text_score"],
        attribute_score=s["attribute_score"],
        location_score=s["location_score"],
        time_score=s["time_score"],
        overall_score=s["overall_score"],
        match_status=s["match_status"],
        match_reasons=s.get("match_reasons", []),
        lost_item=_build_item_summary(lost_doc, "lost_at"),
        found_item=_build_item_summary(found_doc, "found_at"),
        created_at=match_doc["created_at"],
    )


def trigger_matching(
    payload: MatchTriggerRequest,
    current_user: dict[str, Any],
    db: Database,
) -> list[MatchResponse]:
    """Manually trigger or re-run matching for a lost or found report."""
    collection = "lost_items" if payload.report_type == "lost" else "found_items"
    owner_field = "user_id" if payload.report_type == "lost" else "finder_id"
    oid = parse_object_id(payload.report_id, "report_id")

    doc = db[collection].find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    if str(doc[owner_field]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to trigger matching for this report.",
        )

    matches = run_matching_for_report(report_doc=doc, report_type=payload.report_type, db=db)
    return [_format_match(m, db) for m in matches]


def list_matches(current_user: dict[str, Any], db: Database) -> list[MatchResponse]:
    """List matches relevant to the authenticated user (or all matches for admin)."""
    if current_user.get("role") == "admin":
        cursor = db["matches"].find().sort("overall_score", DESCENDING)
        return [_format_match(m, db) for m in cursor]

    user_oid = parse_object_id(current_user["id"], "user_id")
    lost_ids = [d["_id"] for d in db["lost_items"].find({"user_id": user_oid}, {"_id": 1})]
    found_ids = [d["_id"] for d in db["found_items"].find({"finder_id": user_oid}, {"_id": 1})]

    if not lost_ids and not found_ids:
        return []

    cursor = db["matches"].find(
        {"$or": [{"lost_item_id": {"$in": lost_ids}}, {"found_item_id": {"$in": found_ids}}]}
    ).sort("overall_score", DESCENDING)
    return [_format_match(m, db) for m in cursor]


def get_match(match_id: str, current_user: dict[str, Any], db: Database) -> MatchResponse:
    """Retrieve a single match detail if requester is involved or admin."""
    oid = parse_object_id(match_id, "match_id")
    match_doc = db["matches"].find_one({"_id": oid})
    if not match_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    if current_user.get("role") != "admin":
        lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]}, {"user_id": 1})
        found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]}, {"finder_id": 1})
        is_owner = lost_doc and str(lost_doc["user_id"]) == current_user["id"]
        is_finder = found_doc and str(found_doc["finder_id"]) == current_user["id"]
        if not (is_owner or is_finder):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this match.",
            )

    return _format_match(match_doc, db)

