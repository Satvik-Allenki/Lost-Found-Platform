"""Shared LangGraph state definition for The Lost & Found Detective."""

from typing import Any, Optional, TypedDict


class DetectiveState(TypedDict, total=False):
    """Shared state passed across the Supervisor and specialized agents."""

    report_id: str
    report_type: str  # "lost" | "found"
    image_bytes: Optional[bytes]
    extracted_attributes: Optional[dict[str, Any]]
    candidate_matches: list[dict[str, Any]]
    similarity_scores: list[dict[str, Any]]
    selected_match_id: Optional[str]
    verification_id: Optional[str]
    verification_status: Optional[str]
    submitted_answers: Optional[dict[str, str]]
    current_stage: str
    recovery_status: Optional[str]
    requires_admin_review: bool
    error: Optional[str]
    retry_count: int

