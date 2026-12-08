"""Agent 3: Ownership Verification Agent."""

import logging
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.services.gemini_service import (
    GeminiNotConfiguredError,
    GeminiServiceError,
    evaluate_verification_answers,
    generate_verification_questions,
)
from app.services.notification_service import notify_admins, notify_user
from app.utils.mongo import parse_object_id

logger = logging.getLogger(__name__)


def start_verification_for_match(match_id: str, db: Database) -> dict[str, Any]:
    """Retrieve private item details securely, generate questions, and notify the owner."""
    match_oid = parse_object_id(match_id, "match_id")
    existing = db["verifications"].find_one({"match_id": match_oid})
    if existing:
        return existing

    match_doc = db["matches"].find_one({"_id": match_oid})
    if not match_doc:
        raise ValueError(f"Match {match_id} not found.")

    lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
    found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
    if not lost_doc or not found_doc:
        raise ValueError("Lost or found item referenced by match not found.")

    try:
        questions = generate_verification_questions(
            item_name=found_doc["item_name"],
            category=found_doc["category"],
            found_private_features=found_doc["private_features"],
            lost_private_features=lost_doc.get("private_features"),
        )
    except (GeminiNotConfiguredError, GeminiServiceError) as exc:
        logger.warning("Verification question generation unavailable for match %s: %s", match_id, exc)
        db["workflow_logs"].insert_one(
            {
                "report_id": match_oid,
                "report_type": "match",
                "stage": "verification_start",
                "status": "config_missing" if isinstance(exc, GeminiNotConfiguredError) else "failed",
                "error_message": str(exc),
                "retry_count": 0,
                "created_at": datetime.now(timezone.utc),
            }
        )
        raise

    now = datetime.now(timezone.utc)
    verification_doc: dict[str, Any] = {
        "match_id": match_oid,
        "user_id": lost_doc["user_id"],
        "questions": questions,
        "submitted_answers": None,
        "evaluation": None,
        "verification_status": "pending",
        "reviewed_by": None,
        "created_at": now,
    }
    try:
        res = db["verifications"].insert_one(verification_doc)
        verification_doc["_id"] = res.inserted_id
    except DuplicateKeyError:
        dup = db["verifications"].find_one({"match_id": match_oid})
        if dup:
            return dup
        raise

    db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "verifying"}})
    db["lost_items"].update_one({"_id": lost_doc["_id"]}, {"$set": {"status": "verifying"}})
    db["found_items"].update_one({"_id": found_doc["_id"]}, {"$set": {"status": "verifying"}})

    notify_user(
        db,
        user_id=lost_doc["user_id"],
        message=(
            f"A potential match ({round(match_doc['overall_score'])}% confidence) was found for "
            f"'{lost_doc['item_name']}'. Please complete ownership verification."
        ),
        notification_type="verification_required",
        reference_id=match_id,
        email_subject="Lost & Found Detective: Ownership Verification Required",
    )

    db["workflow_logs"].insert_one(
        {
            "report_id": match_oid,
            "report_type": "match",
            "stage": "verification_start",
            "status": "completed",
            "error_message": None,
            "retry_count": 0,
            "created_at": now,
        }
    )
    return verification_doc


def evaluate_verification_submission(
    match_id: str,
    submitted_answers: dict[str, str],
    db: Database,
) -> dict[str, Any]:
    """Evaluate claimant answers against confidential item features."""
    match_oid = parse_object_id(match_id, "match_id")
    ver_doc = db["verifications"].find_one({"match_id": match_oid})
    if not ver_doc:
        raise ValueError(f"Verification session for match {match_id} not found.")

    match_doc = db["matches"].find_one({"_id": match_oid})
    if not match_doc:
        raise ValueError(f"Match {match_id} not found.")
    lost_doc = db["lost_items"].find_one({"_id": match_doc["lost_item_id"]})
    found_doc = db["found_items"].find_one({"_id": match_doc["found_item_id"]})
    if not lost_doc or not found_doc:
        raise ValueError("Lost or found item referenced by match not found.")

    evaluation = evaluate_verification_answers(
        item_name=found_doc["item_name"],
        found_private_features=found_doc["private_features"],
        lost_private_features=lost_doc.get("private_features"),
        questions=ver_doc["questions"],
        submitted_answers=submitted_answers,
    )

    decision = evaluation["decision"]
    status_map = {"PASS": "passed", "UNCERTAIN": "uncertain", "FAIL": "failed"}
    ver_status = status_map[decision]

    db["verifications"].update_one(
        {"_id": ver_doc["_id"]},
        {
            "$set": {
                "submitted_answers": submitted_answers,
                "evaluation": evaluation,
                "verification_status": ver_status,
            }
        },
    )

    if ver_status == "passed":
        db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "verified"}})
    elif ver_status == "uncertain":
        db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "admin_review"}})
        notify_admins(
            db,
            message=f"Verification for match {match_id} ('{found_doc['item_name']}') is UNCERTAIN and needs admin review.",
            notification_type="admin_review_required",
            reference_id=match_id,
        )
    else:
        db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "rejected"}})
        notify_user(
            db,
            user_id=lost_doc["user_id"],
            message=f"Ownership verification for '{found_doc['item_name']}' did not pass. You may request an admin review if needed.",
            notification_type="verification_failed",
            reference_id=match_id,
        )

    db["workflow_logs"].insert_one(
        {
            "report_id": match_oid,
            "report_type": "match",
            "stage": "verification_evaluate",
            "status": "completed",
            "error_message": None,
            "retry_count": 0,
            "created_at": datetime.now(timezone.utc),
        }
    )

    return db["verifications"].find_one({"_id": ver_doc["_id"]}) or ver_doc

