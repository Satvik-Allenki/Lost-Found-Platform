"""Notifications API routes."""

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.controllers.workflows_controller import list_notifications, mark_notification_read
from app.database.connection import get_db
from app.middleware.auth import get_current_user
from app.schemas.workflows import NotificationResponse

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("", response_model=list[NotificationResponse])
def get_my_notifications(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[NotificationResponse]:
    return list_notifications(current_user, db)


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
def mark_as_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> NotificationResponse:
    return mark_notification_read(notification_id, current_user, db)

