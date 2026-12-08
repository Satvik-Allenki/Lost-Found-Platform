"""Lost item reporting API routes."""

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pymongo.database import Database

from app.controllers.items_controller import (
    analyze_lost_item,
    create_lost_item,
    delete_lost_item,
    get_lost_item,
    list_lost_items,
    update_lost_item,
)
from app.database.connection import get_db
from app.middleware.auth import get_current_user
from app.schemas.items import LostItemResponse, PaginatedLostItemsResponse

router = APIRouter(prefix="/api/lost-items", tags=["Lost Items"])


@router.post("", response_model=LostItemResponse, status_code=status.HTTP_201_CREATED)
async def create_lost_report(
    item_name: str = Form(..., min_length=2, max_length=150),
    category: str = Form(..., min_length=2, max_length=80),
    description: str = Form(..., min_length=5, max_length=2000),
    color: str = Form(..., min_length=2, max_length=60),
    brand: Optional[str] = Form(default=None, max_length=80),
    location: str = Form(..., min_length=2, max_length=200),
    lost_at: str = Form(...),
    private_features: str = Form(..., min_length=3, max_length=1000),
    image: Optional[UploadFile] = File(default=None),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> LostItemResponse:
    return await create_lost_item(
        item_name=item_name,
        category=category,
        description=description,
        color=color,
        brand=brand,
        location=location,
        lost_at=lost_at,
        private_features=private_features,
        image=image,
        current_user=current_user,
        db=db,
    )


@router.get("", response_model=PaginatedLostItemsResponse)
def get_lost_reports(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    mine_only: bool = Query(default=False),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> PaginatedLostItemsResponse:
    return list_lost_items(
        page=page,
        limit=limit,
        category=category,
        status_filter=status_filter,
        mine_only=mine_only,
        current_user=current_user,
        db=db,
    )


@router.get("/{item_id}", response_model=LostItemResponse)
def get_lost_report(
    item_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> LostItemResponse:
    return get_lost_item(item_id, current_user, db)


@router.put("/{item_id}", response_model=LostItemResponse)
async def update_lost_report(
    item_id: str,
    item_name: Optional[str] = Form(default=None, min_length=2, max_length=150),
    category: Optional[str] = Form(default=None, min_length=2, max_length=80),
    description: Optional[str] = Form(default=None, min_length=5, max_length=2000),
    color: Optional[str] = Form(default=None, min_length=2, max_length=60),
    brand: Optional[str] = Form(default=None, max_length=80),
    location: Optional[str] = Form(default=None, min_length=2, max_length=200),
    lost_at: Optional[str] = Form(default=None),
    private_features: Optional[str] = Form(default=None, min_length=3, max_length=1000),
    image: Optional[UploadFile] = File(default=None),
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> LostItemResponse:
    return await update_lost_item(
        item_id=item_id,
        item_name=item_name,
        category=category,
        description=description,
        color=color,
        brand=brand,
        location=location,
        lost_at=lost_at,
        private_features=private_features,
        image=image,
        current_user=current_user,
        db=db,
    )


@router.delete("/{item_id}")
def delete_lost_report(
    item_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> dict:
    return delete_lost_item(item_id, current_user, db)


@router.post("/{item_id}/analyze", response_model=LostItemResponse)
def analyze_lost_report(
    item_id: str,
    current_user: dict = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> LostItemResponse:
    return analyze_lost_item(item_id, current_user, db)

