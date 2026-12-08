"""Pydantic schemas for multi-agent outputs and workflow state."""

from typing import Literal, Optional

from pydantic import BaseModel, Field


class ExtractedAttributesSchema(BaseModel):
    """Structured item attributes produced by the Image Understanding Agent."""

    category: str = Field(..., description="Primary item category, e.g. Backpack, Wallet, Electronics")
    color: list[str] = Field(default_factory=list, description="Dominant observed or described colors")
    brand: Optional[str] = Field(default=None, description="Visible or stated brand name if identifiable")
    features: list[str] = Field(
        default_factory=list,
        description="Distinctive visible characteristics, logos, pockets, scratches, or accessories",
    )
    description_summary: str = Field(
        ...,
        description="Concise normalized summary combining visual and text details",
    )
    missing_or_uncertain: list[str] = Field(
        default_factory=list,
        description="Attributes that are unclear, occluded, or missing from image and text",
    )


class VerificationQuestionItem(BaseModel):
    id: str
    prompt: str


class VerificationQuestionsSchema(BaseModel):
    """Structured ownership verification questions generated from private features."""

    questions: list[VerificationQuestionItem] = Field(..., min_length=2, max_length=5)


class VerificationEvaluationSchema(BaseModel):
    """Structured assessment of ownership verification answers."""

    decision: Literal["PASS", "UNCERTAIN", "FAIL"]
    confidence: float = Field(..., ge=0.0, le=100.0)
    reasoning: str

