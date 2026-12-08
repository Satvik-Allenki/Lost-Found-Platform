"""Recovery coordination API routes."""

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.controllers.workflows_controller import (
    confirm_recovery,
    list_recoveries,
    update_recovery_status,
)
from app.database.connection import get_db
from app.middleware.auth import get_current_user
from app.schemas.workflows import (
    RecoveryConfirmRequest,
    RecoveryResponse,
    RecoveryStatusUpdateRequest,
)

router = APIRouter(prefix="/api/recoveries", tags=["Recoveries"])


@router.post("/{match_id}/confirm", response_model=RecoveryResponse)
def confirm_recovery_handover(
    match_id: str,
    payload: RecoveryConfirmRequest = RecoveryConfirmRequest(),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> RecoveryResponse:
    return confirm_recovery(match_id, payload, current_user, db)


@router.get("", response_model=list[RecoveryResponse])
def get_user_recoveries(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[RecoveryResponse]:
    return list_recoveries(current_user, db)


@router.patch("/{recovery_id}/status", response_model=RecoveryResponse)
def patch_recovery_status(
    recovery_id: str,
    payload: RecoveryStatusUpdateRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> RecoveryResponse:
    return update_recovery_status(recovery_id, payload, current_user, db)

