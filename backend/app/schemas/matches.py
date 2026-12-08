"""Pydantic schemas for lost/found item matches."""

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field


class MatchTriggerRequest(BaseModel):
    report_id: str
    report_type: Literal["lost", "found"]


class MatchItemSummary(BaseModel):
    """Public-safe item summary embedded in match responses (never includes private_features)."""

    id: str
    item_name: str
    category: str
    color: str
    brand: Optional[str] = None
    description: str
    image_url: Optional[str] = None
    location: str
    event_time: datetime
    status: str


class MatchResponse(BaseModel):
    id: str
    lost_item_id: str
    found_item_id: str
    image_score: float
    text_score: float
    attribute_score: float
    location_score: float
    time_score: float
    overall_score: float
    match_status: str
    match_reasons: list[str] = Field(default_factory=list)
    lost_item: Optional[MatchItemSummary] = None
    found_item: Optional[MatchItemSummary] = None
    created_at: datetime

