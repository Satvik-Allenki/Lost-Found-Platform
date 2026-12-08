"""Pydantic schemas for lost and found item reports."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

ItemStatus = Literal["active", "matched", "verifying", "recovering", "recovered", "closed"]


class LostItemResponse(BaseModel):
    id: str
    user_id: str
    item_name: str
    category: str
    description: str
    color: str
    brand: Optional[str] = None
    image_url: Optional[str] = None
    location: str
    lost_at: datetime
    private_features: Optional[str] = None
    extracted_attributes: Optional[dict[str, Any]] = None
    status: ItemStatus = "active"
    workflow_status: str = "pending_ai"
    created_at: datetime


class FoundItemResponse(BaseModel):
    id: str
    finder_id: str
    item_name: str
    category: str
    description: str
    color: str
    brand: Optional[str] = None
    image_url: Optional[str] = None
    location: str
    found_at: datetime
    distinctive_features: Optional[str] = None
    private_features: Optional[str] = None
    extracted_attributes: Optional[dict[str, Any]] = None
    status: ItemStatus = "active"
    workflow_status: str = "pending_ai"
    created_at: datetime


class PaginatedLostItemsResponse(BaseModel):
    items: list[LostItemResponse] = Field(default_factory=list)
    total: int
    page: int
    limit: int
    pages: int


class PaginatedFoundItemsResponse(BaseModel):
    items: list[FoundItemResponse] = Field(default_factory=list)
    total: int
    page: int
    limit: int
    pages: int

