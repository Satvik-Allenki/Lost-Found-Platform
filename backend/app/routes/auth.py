"""Authentication API routes."""

from fastapi import APIRouter, Depends, Request, status
from pymongo.database import Database

from app.controllers.auth_controller import get_me, login_user, register_user
from app.database.connection import get_db
from app.middleware.auth import get_current_user
from app.middleware.rate_limit import limiter
from app.schemas.auth import TokenResponse, UserLoginRequest, UserPublicResponse, UserRegisterRequest

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register(
    request: Request,
    payload: UserRegisterRequest,
    db: Database = Depends(get_db),
) -> TokenResponse:
    return register_user(payload, db)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("15/minute")
def login(
    request: Request,
    payload: UserLoginRequest,
    db: Database = Depends(get_db),
) -> TokenResponse:
    return login_user(payload, db)


@router.get("/me", response_model=UserPublicResponse)
def read_current_user(current_user: dict = Depends(get_current_user)) -> UserPublicResponse:
    return get_me(current_user)

