"""Administrator API routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pymongo.database import Database

from app.controllers.workflows_controller import (
    get_admin_dashboard,
    get_admin_matches,
    get_admin_reports,
    get_admin_verifications,
    review_verification_by_admin,
)
from app.database.connection import get_db
from app.middleware.auth import require_admin
from app.schemas.matches import MatchResponse
from app.schemas.workflows import (
    AdminDashboardResponse,
    AdminVerificationDetailResponse,
    AdminVerificationReviewRequest,
    VerificationResponse,
)

router = APIRouter(prefix="/api/admin", tags=["Admin"])


@router.get("/dashboard", response_model=AdminDashboardResponse)
def admin_dashboard(
    _admin: dict = Depends(require_admin),
    db: Database = Depends(get_db),
) -> AdminDashboardResponse:
    return get_admin_dashboard(db)


@router.get("/reports")
def admin_reports(
    limit: int = Query(default=25, ge=1, le=100),
    _admin: dict = Depends(require_admin),
    db: Database = Depends(get_db),
) -> dict:
    return get_admin_reports(db, limit=limit)


@router.get("/matches", response_model=list[MatchResponse])
def admin_matches(
    admin: dict = Depends(require_admin),
    db: Database = Depends(get_db),
) -> list[MatchResponse]:
    return get_admin_matches(admin, db)


@router.get("/verifications", response_model=list[AdminVerificationDetailResponse])
def admin_verifications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    _admin: dict = Depends(require_admin),
    db: Database = Depends(get_db),
) -> list[AdminVerificationDetailResponse]:
    return get_admin_verifications(status_filter, db)


@router.post("/verifications/{verification_id}/review", response_model=VerificationResponse)
def admin_review_verification(
    verification_id: str,
    payload: AdminVerificationReviewRequest,
    admin: dict = Depends(require_admin),
    db: Database = Depends(get_db),
) -> VerificationResponse:
    return review_verification_by_admin(verification_id, payload, admin, db)

