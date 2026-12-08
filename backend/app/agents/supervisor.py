"""Supervisor Agent: LangGraph Multi-Agent Orchestrator."""

import logging
from datetime import datetime, timezone
from typing import Optional, cast

from langgraph.graph import END, StateGraph
from pymongo.database import Database

from app.agents.image_agent import run_image_understanding
from app.agents.matching_agent import run_matching_for_report
from app.agents.recovery_agent import initiate_recovery_for_match
from app.agents.state import DetectiveState
from app.agents.verification_agent import (
    evaluate_verification_submission,
    start_verification_for_match,
)
from app.services.notification_service import notify_admins, notify_user
from app.utils.mongo import parse_object_id

logger = logging.getLogger(__name__)


def _build_report_graph(db: Database):
    """Build LangGraph workflow for incoming lost/found reports."""

    def supervisor_init(state: DetectiveState) -> DetectiveState:
        return {
            **state,
            "current_stage": "supervisor_init",
            "requires_admin_review": False,
            "retry_count": state.get("retry_count", 0),
        }

    def image_understanding_node(state: DetectiveState) -> DetectiveState:
        report_type = state.get("report_type", "lost")
        report_id = state.get("report_id", "")
        collection = "lost_items" if report_type == "lost" else "found_items"
        oid = parse_object_id(report_id, "report_id")
        doc = db[collection].find_one({"_id": oid})
        if not doc:
            return {**state, "current_stage": "error", "error": "Report not found"}

        attrs = run_image_understanding(
            report_doc=doc,
            report_type=report_type,
            db=db,
            image_bytes=state.get("image_bytes"),
        )
        return {
            **state,
            "extracted_attributes": attrs,
            "current_stage": "image_understanding",
        }

    def matching_node(state: DetectiveState) -> DetectiveState:
        report_type = state.get("report_type", "lost")
        report_id = state.get("report_id", "")
        collection = "lost_items" if report_type == "lost" else "found_items"
        oid = parse_object_id(report_id, "report_id")
        doc = db[collection].find_one({"_id": oid})
        if not doc:
            return {**state, "current_stage": "error", "error": "Report not found"}

        matches = run_matching_for_report(
            report_doc=doc,
            report_type=report_type,
            db=db,
            image_bytes=state.get("image_bytes"),
        )
        top_match = matches[0] if matches else None
        return {
            **state,
            "candidate_matches": [{"id": str(m["_id"]), "status": m["match_status"]} for m in matches],
            "similarity_scores": [
                {"match_id": str(m["_id"]), "overall_score": m["overall_score"]} for m in matches
            ],
            "selected_match_id": str(top_match["_id"]) if top_match else None,
            "current_stage": "matching",
        }

    def route_after_matching(state: DetectiveState) -> str:
        candidates = state.get("candidate_matches") or []
        if any(c["status"] == "high_confidence" for c in candidates):
            return "verification_start"
        if any(c["status"] == "medium_confidence" for c in candidates):
            return "flag_admin_review"
        return "keep_active"

    def verification_start_node(state: DetectiveState) -> DetectiveState:
        match_id = state.get("selected_match_id")
        if not match_id:
            return {**state, "current_stage": "keep_active"}
        try:
            ver_doc = start_verification_for_match(match_id, db)
            return {
                **state,
                "verification_id": str(ver_doc["_id"]),
                "verification_status": ver_doc["verification_status"],
                "current_stage": "verification_started",
            }
        except Exception as exc:
            logger.warning("Could not auto-start verification for match %s: %s", match_id, exc)
            return {
                **state,
                "error": str(exc),
                "current_stage": "verification_deferred",
            }

    def flag_admin_review_node(state: DetectiveState) -> DetectiveState:
        match_id = state.get("selected_match_id")
        if match_id:
            match_oid = parse_object_id(match_id, "match_id")
            db["matches"].update_one({"_id": match_oid}, {"$set": {"match_status": "admin_review"}})
            notify_admins(
                db,
                message=f"Medium-confidence match {match_id} requires administrator review.",
                notification_type="admin_review_required",
                reference_id=match_id,
            )
        return {
            **state,
            "requires_admin_review": True,
            "current_stage": "admin_review_flagged",
        }

    def keep_active_node(state: DetectiveState) -> DetectiveState:
        return {**state, "current_stage": "active_awaiting_future_match"}

    graph = StateGraph(DetectiveState)
    graph.add_node("supervisor_init", supervisor_init)
    graph.add_node("image_understanding", image_understanding_node)
    graph.add_node("matching", matching_node)
    graph.add_node("verification_start", verification_start_node)
    graph.add_node("flag_admin_review", flag_admin_review_node)
    graph.add_node("keep_active", keep_active_node)

    graph.set_entry_point("supervisor_init")
    graph.add_edge("supervisor_init", "image_understanding")
    graph.add_edge("image_understanding", "matching")
    graph.add_conditional_edges(
        "matching",
        route_after_matching,
        {
            "verification_start": "verification_start",
            "flag_admin_review": "flag_admin_review",
            "keep_active": "keep_active",
        },
    )
    graph.add_edge("verification_start", END)
    graph.add_edge("flag_admin_review", END)
    graph.add_edge("keep_active", END)

    return graph.compile()


def _build_verification_graph(db: Database):
    """Build LangGraph workflow for verification answer evaluation and recovery handoff."""

    def verification_eval_node(state: DetectiveState) -> DetectiveState:
        match_id = state.get("selected_match_id")
        if not match_id:
            return {
                **state,
                "verification_status": "error",
                "error": "Missing selected_match_id",
                "current_stage": "verification_error",
            }
        answers = state.get("submitted_answers") or {}
        try:
            ver_doc = evaluate_verification_submission(match_id, answers, db)
            return {
                **state,
                "verification_id": str(ver_doc["_id"]),
                "verification_status": ver_doc["verification_status"],
                "current_stage": "verification_evaluated",
            }
        except Exception as exc:
            logger.error("Verification evaluation failed for match %s: %s", match_id, exc)
            db["workflow_logs"].insert_one(
                {
                    "report_id": parse_object_id(match_id, "match_id"),
                    "report_type": "match",
                    "stage": "verification_evaluate",
                    "status": "failed",
                    "error_message": str(exc),
                    "retry_count": state.get("retry_count", 0),
                    "created_at": datetime.now(timezone.utc),
                }
            )
            return {
                **state,
                "verification_status": "error",
                "error": str(exc),
                "current_stage": "verification_error",
            }

    def route_after_verification(state: DetectiveState) -> str:
        status_val = state.get("verification_status")
        if status_val == "passed":
            return "recovery_coordinate"
        if status_val == "uncertain":
            return "escalate_admin"
        return "reject_or_error"

    def recovery_coordinate_node(state: DetectiveState) -> DetectiveState:
        match_id = state.get("selected_match_id")
        if not match_id:
            return {**state, "error": "Missing selected_match_id", "current_stage": "error"}
        rec = initiate_recovery_for_match(match_id, db)
        return {
            **state,
            "recovery_status": rec["recovery_status"],
            "current_stage": "recovery_coordinated",
        }

    def escalate_admin_node(state: DetectiveState) -> DetectiveState:
        return {
            **state,
            "requires_admin_review": True,
            "current_stage": "escalated_to_admin",
        }

    def reject_or_error_node(state: DetectiveState) -> DetectiveState:
        return {
            **state,
            "current_stage": "verification_rejected" if state.get("verification_status") == "failed" else "error",
        }

    graph = StateGraph(DetectiveState)
    graph.add_node("verification_eval", verification_eval_node)
    graph.add_node("recovery_coordinate", recovery_coordinate_node)
    graph.add_node("escalate_admin", escalate_admin_node)
    graph.add_node("reject_or_error", reject_or_error_node)

    graph.set_entry_point("verification_eval")
    graph.add_conditional_edges(
        "verification_eval",
        route_after_verification,
        {
            "recovery_coordinate": "recovery_coordinate",
            "escalate_admin": "escalate_admin",
            "reject_or_error": "reject_or_error",
        },
    )
    graph.add_edge("recovery_coordinate", END)
    graph.add_edge("escalate_admin", END)
    graph.add_edge("reject_or_error", END)

    return graph.compile()


def run_report_workflow(
    *,
    report_id: str,
    report_type: str,
    db: Database,
    image_bytes: Optional[bytes] = None,
) -> DetectiveState:
    """Invoke the LangGraph Supervisor workflow when a lost or found report is submitted."""
    compiled = _build_report_graph(db)
    initial_state: DetectiveState = {
        "report_id": report_id,
        "report_type": report_type,
        "image_bytes": image_bytes,
        "candidate_matches": [],
        "similarity_scores": [],
        "requires_admin_review": False,
        "retry_count": 0,
        "current_stage": "submitted",
    }
    return cast(DetectiveState, compiled.invoke(initial_state))


def run_verification_workflow(
    *,
    match_id: str,
    submitted_answers: dict[str, str],
    db: Database,
) -> DetectiveState:
    """Invoke the LangGraph Supervisor workflow when verification answers are submitted."""
    compiled = _build_verification_graph(db)
    initial_state: DetectiveState = {
        "selected_match_id": match_id,
        "submitted_answers": submitted_answers,
        "requires_admin_review": False,
        "retry_count": 0,
        "current_stage": "answers_submitted",
    }
    return cast(DetectiveState, compiled.invoke(initial_state))

