"""Pydantic schemas for verifications, recoveries, notifications, and admin review."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class VerificationSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(..., min_length=1)


class VerificationResponse(BaseModel):
    id: str
    match_id: str
    user_id: str
    questions: list[dict[str, str]] = Field(default_factory=list)
    submitted_answers: Optional[dict[str, str]] = None
    evaluation: Optional[dict[str, Any]] = None
    verification_status: str
    reviewed_by: Optional[str] = None
    created_at: datetime


class AdminVerificationDetailResponse(VerificationResponse):
    """Extended verification view for administrators reviewing uncertain/disputed claims."""

    item_name: Optional[str] = None
    lost_private_features: Optional[str] = None
    found_private_features: Optional[str] = None


class AdminVerificationReviewRequest(BaseModel):
    decision: Literal["approve", "reject"]
    notes: Optional[str] = Field(default=None, max_length=500)


class RecoveryConfirmRequest(BaseModel):
    handover_location: Optional[str] = Field(default=None, max_length=200)


class RecoveryStatusUpdateRequest(BaseModel):
    recovery_status: Literal["pending_handover", "owner_confirmed", "finder_confirmed", "recovered", "disputed"]


class RecoveryResponse(BaseModel):
    id: str
    match_id: str
    owner_id: str
    finder_id: str
    item_name: Optional[str] = None
    image_url: Optional[str] = None
    handover_location: str
    owner_confirmation: bool
    finder_confirmation: bool
    recovery_status: str
    recovered_at: Optional[datetime] = None
    created_at: Optional[datetime] = None


class NotificationResponse(BaseModel):
    id: str
    user_id: str
    message: str
    notification_type: str
    reference_id: Optional[str] = None
    read_status: bool
    created_at: datetime


class AdminDashboardResponse(BaseModel):
    total_users: int
    total_lost_reports: int
    total_found_reports: int
    total_matches: int
    pending_verifications: int
    uncertain_verifications: int
    recovered_items: int
    workflow_failures: int

