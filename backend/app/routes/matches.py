"""Matching API routes."""

from fastapi import APIRouter, Depends
from pymongo.database import Database

from app.controllers.matches_controller import get_match, list_matches, trigger_matching
from app.database.connection import get_db
from app.middleware.auth import get_current_user
from app.schemas.matches import MatchResponse, MatchTriggerRequest

router = APIRouter(prefix="/api/matches", tags=["Matches"])


@router.post("/trigger", response_model=list[MatchResponse])
def trigger_match_search(
    payload: MatchTriggerRequest,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[MatchResponse]:
    return trigger_matching(payload, current_user, db)


@router.get("", response_model=list[MatchResponse])
def get_user_matches(
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> list[MatchResponse]:
    return list_matches(current_user, db)


@router.get("/{match_id}", response_model=MatchResponse)
def get_match_detail(
    match_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> MatchResponse:
    return get_match(match_id, current_user, db)

