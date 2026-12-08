"""Controllers for verification, recovery, notifications, and admin workflows."""

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from pymongo import DESCENDING
from pymongo.database import Database

from app.agents.recovery_agent import confirm_handover_for_match, initiate_recovery_for_match
from app.agents.supervisor import run_verification_workflow
from app.agents.verification_agent import start_verification_for_match
from app.controllers.matches_controller import list_matches
from app.schemas.workflows import (
    AdminDashboardResponse,
    AdminVerificationDetailResponse,
    AdminVerificationReviewRequest,
    NotificationResponse,
    RecoveryConfirmRequest,
    RecoveryResponse,
    RecoveryStatusUpdateRequest,
    VerificationResponse,
    VerificationSubmitRequest,
)
from app.services.gemini_service import GeminiNotConfiguredError, GeminiServiceError
from app.services.notification_service import notify_user
from app.utils.mongo import parse_object_id, serialize_doc


def _assert_match_participant(match_doc: dict[str, Any], current_user: dict[str, Any], db: Database) -> tuple[dict, dict]:
    lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
    found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
    if not lost_doc or not found_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match items not found.")

    if current_user.get("role") != "admin":
        is_owner = str(lost_doc["user_id"]) == current_user["id"]
        is_finder = str(found_doc["finder_id"]) == current_user["id"]
        if not (is_owner or is_finder):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this match.",
            )
    return lost_doc, found_doc


# --- Verifications ---

def start_verification(match_id: str, current_user: dict[str, Any], db: Database) -> VerificationResponse:
    match_oid = parse_object_id(match_id, "match_id")
    match_doc = db["matches"].find_one({"_id": match_oid})
    if not match_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    lost_doc, _ = _assert_match_participant(match_doc, current_user, db)
    if str(lost_doc["user_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the lost-item owner or an administrator can start verification.",
        )

    try:
        ver_doc = start_verification_for_match(match_id, db)
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return VerificationResponse(**serialize_doc(ver_doc))


def submit_verification(
    match_id: str,
    payload: VerificationSubmitRequest,
    current_user: dict[str, Any],
    db: Database,
) -> VerificationResponse:
    match_oid = parse_object_id(match_id, "match_id")
    match_doc = db["matches"].find_one({"_id": match_oid})
    if not match_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    lost_doc, _ = _assert_match_participant(match_doc, current_user, db)
    if str(lost_doc["user_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the claimant (lost-item owner) can submit verification answers.",
        )

    ver_doc = db["verifications"].find_one({"match_id": match_oid})
    if not ver_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification session has not been started for this match.",
        )

    state = run_verification_workflow(
        match_id=match_id,
        submitted_answers=payload.answers,
        db=db,
    )
    if state.get("error"):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Verification evaluation failed: {state.get('error')}",
        )

    updated = db["verifications"].find_one({"match_id": match_oid}) or ver_doc
    return VerificationResponse(**serialize_doc(updated))


def get_verification(match_id: str, current_user: dict[str, Any], db: Database) -> VerificationResponse:
    match_oid = parse_object_id(match_id, "match_id")
    match_doc = db["matches"].find_one({"_id": match_oid})
    if not match_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match not found.")

    _assert_match_participant(match_doc, current_user, db)
    ver_doc = db["verifications"].find_one({"match_id": match_oid})
    if not ver_doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification session not found for this match.",
        )
    return VerificationResponse(**serialize_doc(ver_doc))


# --- Recoveries ---

def _enrich_recovery(rec_doc: dict[str, Any], db: Database) -> RecoveryResponse:
    s = serialize_doc(rec_doc)
    match_doc = db["matches"].find_one({"_id": rec_doc["match_id"]})
    item_name = None
    image_url = None
    if match_doc:
        found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
        lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
        ref = found_doc or lost_doc
        if ref:
            item_name = ref.get("item_name")
            image_url = ref.get("image_url")
    s["item_name"] = item_name
    s["image_url"] = image_url
    return RecoveryResponse(**s)


def confirm_recovery(
    match_id: str,
    payload: RecoveryConfirmRequest,
    current_user: dict[str, Any],
    db: Database,
) -> RecoveryResponse:
    try:
        updated = confirm_handover_for_match(
            match_id=match_id,
            user_id=current_user["id"],
            user_role=current_user.get("role", "student"),
            db=db,
            handover_location=payload.handover_location,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return _enrich_recovery(updated, db)


def list_recoveries(current_user: dict[str, Any], db: Database) -> list[RecoveryResponse]:
    if current_user.get("role") == "admin":
        cursor = db["recoveries"].find().sort("created_at", DESCENDING)
    else:
        user_oid = parse_object_id(current_user["id"], "user_id")
        cursor = (
            db["recoveries"]
            .find({"$or": [{"owner_id": user_oid}, {"finder_id": user_oid}]})
            .sort("created_at", DESCENDING)
        )
    return [_enrich_recovery(doc, db) for doc in cursor]


def update_recovery_status(
    recovery_id: str,
    payload: RecoveryStatusUpdateRequest,
    current_user: dict[str, Any],
    db: Database,
) -> RecoveryResponse:
    oid = parse_object_id(recovery_id, "recovery_id")
    rec = db["recoveries"].find_one({"_id": oid})
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recovery record not found.")

    is_participant = (
        str(rec["owner_id"]) == current_user["id"] or str(rec["finder_id"]) == current_user["id"]
    )
    is_admin = current_user.get("role") == "admin"

    if not (is_participant or is_admin):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized.")

    if payload.recovery_status == "recovered" and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Use /confirm for dual-party confirmation; only admins can force 'recovered' status.",
        )

    updates: dict[str, Any] = {"recovery_status": payload.recovery_status}
    if payload.recovery_status == "recovered":
        updates["recovered_at"] = datetime.now(timezone.utc)

    db["recoveries"].update_one({"_id": oid}, {"$set": updates})
    updated = db["recoveries"].find_one({"_id": oid}) or rec
    return _enrich_recovery(updated, db)


# --- Notifications ---

def list_notifications(current_user: dict[str, Any], db: Database) -> list[NotificationResponse]:
    user_oid = parse_object_id(current_user["id"], "user_id")
    cursor = db["notifications"].find({"user_id": user_oid}).sort("created_at", DESCENDING).limit(50)
    return [NotificationResponse(**serialize_doc(doc)) for doc in cursor]


def mark_notification_read(
    notification_id: str,
    current_user: dict[str, Any],
    db: Database,
) -> NotificationResponse:
    oid = parse_object_id(notification_id, "notification_id")
    doc = db["notifications"].find_one({"_id": oid})
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    if str(doc["user_id"]) != current_user["id"] and current_user.get("role") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized.")

    db["notifications"].update_one({"_id": oid}, {"$set": {"read_status": True}})
    updated = db["notifications"].find_one({"_id": oid}) or doc
    return NotificationResponse(**serialize_doc(updated))


# --- Admin ---

def get_admin_dashboard(db: Database) -> AdminDashboardResponse:
    return AdminDashboardResponse(
        total_users=db["users"].count_documents({}),
        total_lost_reports=db["lost_items"].count_documents({}),
        total_found_reports=db["found_items"].count_documents({}),
        total_matches=db["matches"].count_documents({}),
        pending_verifications=db["verifications"].count_documents({"verification_status": "pending"}),
        uncertain_verifications=db["verifications"].count_documents({"verification_status": "uncertain"}),
        recovered_items=db["recoveries"].count_documents({"recovery_status": "recovered"}),
        workflow_failures=db["workflow_logs"].count_documents({"status": {"$in": ["failed", "config_missing"]}}),
    )


def get_admin_reports(db: Database, limit: int = 25) -> dict[str, Any]:
    lost = [serialize_doc(d) for d in db["lost_items"].find({}, {"embedding": 0}).sort("created_at", DESCENDING).limit(limit)]
    found = [serialize_doc(d) for d in db["found_items"].find({}, {"embedding": 0}).sort("created_at", DESCENDING).limit(limit)]
    failures = [
        serialize_doc(d)
        for d in db["workflow_logs"]
        .find({"status": {"$in": ["failed", "config_missing"]}})
        .sort("created_at", DESCENDING)
        .limit(limit)
    ]
    return {"lost_items": lost, "found_items": found, "workflow_failures": failures}


def get_admin_matches(current_user: dict[str, Any], db: Database):
    return list_matches(current_user, db)


def get_admin_verifications(status_filter: Optional[str], db: Database) -> list[AdminVerificationDetailResponse]:
    query: dict[str, Any] = {}
    if status_filter:
        query["verification_status"] = status_filter
    cursor = db["verifications"].find(query).sort("created_at", DESCENDING)
    results: list[AdminVerificationDetailResponse] = []
    for doc in cursor:
        s = serialize_doc(doc)
        match_doc = db["matches"].find_one({"_id": doc["match_id"]})
        if match_doc:
            lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
            found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
            s["item_name"] = (found_doc or lost_doc or {}).get("item_name")
            s["lost_private_features"] = (lost_doc or {}).get("private_features")
            s["found_private_features"] = (found_doc or {}).get("private_features")
        results.append(AdminVerificationDetailResponse(**s))
    return results


def review_verification_by_admin(
    verification_id: str,
    payload: AdminVerificationReviewRequest,
    current_user: dict[str, Any],
    db: Database,
) -> VerificationResponse:
    oid = parse_object_id(verification_id, "verification_id")
    ver_doc = db["verifications"].find_one({"_id": oid})
    if not ver_doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification not found.")

    admin_oid = parse_object_id(current_user["id"], "admin_id")
    match_oid = ver_doc["match_id"]
    match_id = str(match_oid)

    if payload.decision == "approve":
        new_status = "admin_approved"
        db["verifications"].update_one(
            {"_id": oid},
            {
                "$set": {
                    "verification_status": new_status,
                    "reviewed_by": admin_oid,
                    "admin_notes": payload.notes,
                }
            },
        )
        db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "verified"}})
        initiate_recovery_for_match(match_id, db)
    else:
        new_status = "admin_rejected"
        db["verifications"].update_one(
            {"_id": oid},
            {
                "$set": {
                    "verification_status": new_status,
                    "reviewed_by": admin_oid,
                    "admin_notes": payload.notes,
                }
            },
        )
        db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "rejected"}})
        notify_user(
            db,
            user_id=ver_doc["user_id"],
            message="An administrator reviewed your ownership claim and could not verify ownership.",
            notification_type="verification_rejected",
            reference_id=match_id,
        )

    updated = db["verifications"].find_one({"_id": oid}) or ver_doc
    return VerificationResponse(**serialize_doc(updated))

