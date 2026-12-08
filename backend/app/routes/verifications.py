"""Ownership verification API routes."""

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.controllers.workflows_controller import (
    get_verification,
    start_verification,
    submit_verification,
)
from app.database.connection import get_db
from app.middleware.auth import get_current_user
from app.schemas.workflows import VerificationResponse, VerificationSubmitRequest

router = APIRouter(prefix="/api/verifications", tags=["Verifications"])


@router.post("/{match_id}/start", response_model=VerificationResponse)
def start_verification_session(
    match_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> VerificationResponse:
    return start_verification(match_id, current_user, db)


@router.post("/{match_id}/submit", response_model=VerificationResponse)
def submit_verification_answers(
    match_id: str,
    payload: VerificationSubmitRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> VerificationResponse:
    return submit_verification(match_id, payload, current_user, db)


@router.get("/{match_id}", response_model=VerificationResponse)
def get_verification_session(
    match_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> VerificationResponse:
    return get_verification(match_id, current_user, db)

