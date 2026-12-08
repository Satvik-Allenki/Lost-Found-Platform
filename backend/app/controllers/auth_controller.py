"""Authentication controller logic."""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.schemas.auth import TokenResponse, UserLoginRequest, UserPublicResponse, UserRegisterRequest
from app.utils.mongo import serialize_doc
from app.utils.security import create_access_token, hash_password, verify_password


def register_user(payload: UserRegisterRequest, db: Database) -> TokenResponse:
    """Register a new student account and issue a JWT."""
    normalized_email = payload.email.strip().lower()
    if db["users"].find_one({"email": normalized_email}):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    now = datetime.now(timezone.utc)
    user_doc: dict[str, Any] = {
        "name": payload.name.strip(),
        "email": normalized_email,
        "password_hash": hash_password(payload.password),
        "role": "student",
        "created_at": now,
    }

    try:
        result = db["users"].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    user_doc["_id"] = result.inserted_id
    user_doc.pop("password_hash", None)
    user_data = serialize_doc(user_doc)
    token = create_access_token(user_data["id"], user_data["email"], user_data["role"])
    return TokenResponse(access_token=token, user=UserPublicResponse(**user_data))


def login_user(payload: UserLoginRequest, db: Database) -> TokenResponse:
    """Authenticate an existing user by email and password."""
    normalized_email = payload.email.strip().lower()
    user_doc = db["users"].find_one({"email": normalized_email})
    if not user_doc or not verify_password(payload.password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user_doc.pop("password_hash", None)
    user_data = serialize_doc(user_doc)
    token = create_access_token(user_data["id"], user_data["email"], user_data["role"])
    return TokenResponse(access_token=token, user=UserPublicResponse(**user_data))


def get_me(current_user: dict[str, Any]) -> UserPublicResponse:
    """Return the authenticated user's profile."""
    return UserPublicResponse(**current_user)

