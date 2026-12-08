"""Google Gemini multimodal service for image understanding and verification."""

import logging
from typing import Any, Optional

from google import genai
from google.genai import types

from app.config import get_settings
from app.schemas.agents import (
    ExtractedAttributesSchema,
    VerificationEvaluationSchema,
    VerificationQuestionsSchema,
)

logger = logging.getLogger(__name__)


class GeminiNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or still set to a placeholder."""


class GeminiServiceError(RuntimeError):
    """Raised when a Gemini API call fails or returns invalid structured output."""


def detect_image_mime_type(data: bytes) -> str:
    """Detect image MIME type from magic bytes."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/jpeg"


def _get_gemini_client() -> genai.Client:
    settings = get_settings()
    if not settings.is_gemini_configured:
        raise GeminiNotConfiguredError(
            "GEMINI_API_KEY is not configured. Add a valid Google Gemini API key in backend/.env."
        )
    return genai.Client(api_key=settings.gemini_api_key)


def extract_item_attributes(
    *,
    item_name: str,
    category: str,
    color: str,
    brand: Optional[str],
    description: str,
    distinctive_features: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
) -> dict[str, Any]:
    """Use Gemini Vision (or text fallback if no image) to extract structured item attributes."""
    settings = get_settings()
    client = _get_gemini_client()

    prompt = (
        "You are an expert lost-and-found visual inspection agent. "
        "Analyze the item information (and attached image if provided) and extract accurate, "
        "public-safe structured attributes. Do NOT invent brand logos or features not supported "
        "by the image or text. List any unclear or missing details in 'missing_or_uncertain'.\n\n"
        f"Reported Item Name: {item_name}\n"
        f"Reported Category: {category}\n"
        f"Reported Color: {color}\n"
        f"Reported Brand: {brand or 'Unspecified'}\n"
        f"Description: {description}\n"
        f"Distinctive Visible Features: {distinctive_features or 'None provided'}\n"
    )

    contents: list[Any] = []
    if image_bytes:
        mime_type = detect_image_mime_type(image_bytes)
        contents.append(types.Part.from_bytes(data=image_bytes, mime_type=mime_type))
    contents.append(prompt)

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ExtractedAttributesSchema,
                temperature=0.1,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise GeminiServiceError("Gemini returned an empty response for attribute extraction.")
        parsed = ExtractedAttributesSchema.model_validate_json(raw_text)
        return parsed.model_dump()
    except GeminiNotConfiguredError:
        raise
    except GeminiServiceError:
        raise
    except Exception as exc:
        logger.error("Gemini attribute extraction failed: %s", exc)
        raise GeminiServiceError(f"Gemini attribute extraction failed: {exc}") from exc


def generate_verification_questions(
    *,
    item_name: str,
    category: str,
    found_private_features: str,
    lost_private_features: Optional[str] = None,
) -> list[dict[str, str]]:
    """Generate 3 ownership verification questions without revealing private answers."""
    settings = get_settings()
    client = _get_gemini_client()

    prompt = (
        "You are an Ownership Verification Agent for a campus lost-and-found system.\n"
        "Generate 3 concise, specific questions to verify whether the claimant is the true owner.\n"
        "CRITICAL SECURITY RULES:\n"
        "1. Base questions on the private identifying details below, NOT just publicly visible details.\n"
        "2. NEVER reveal, hint at, or include the expected answer inside the question text.\n"
        "3. Return question IDs 'q1', 'q2', 'q3'.\n\n"
        f"Item: {item_name} ({category})\n"
        f"Finder's Private Details: {found_private_features}\n"
        f"Claimant's Prior Private Note: {lost_private_features or 'None'}\n"
    )

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VerificationQuestionsSchema,
                temperature=0.2,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise GeminiServiceError("Gemini returned an empty response for verification questions.")
        parsed = VerificationQuestionsSchema.model_validate_json(raw_text)
        return [q.model_dump() for q in parsed.questions]
    except (GeminiNotConfiguredError, GeminiServiceError):
        raise
    except Exception as exc:
        logger.error("Gemini verification question generation failed: %s", exc)
        raise GeminiServiceError(f"Gemini verification question generation failed: {exc}") from exc


def evaluate_verification_answers(
    *,
    item_name: str,
    found_private_features: str,
    lost_private_features: Optional[str],
    questions: list[dict[str, str]],
    submitted_answers: dict[str, str],
) -> dict[str, Any]:
    """Evaluate claimant answers against private item details -> PASS, UNCERTAIN, or FAIL."""
    settings = get_settings()
    client = _get_gemini_client()

    qa_pairs = "\n".join(
        f"- [{q['id']}] {q['prompt']} -> Answer: {submitted_answers.get(q['id'], '')}"
        for q in questions
    )
    prompt = (
        "You are an Ownership Verification Evaluation Agent.\n"
        "Compare the claimant's answers against the confidential ground-truth item details.\n"
        "Return decision:\n"
        "- 'PASS' if answers clearly match the private details.\n"
        "- 'UNCERTAIN' if answers are partially accurate, vague, or ambiguous (escalates to human admin).\n"
        "- 'FAIL' if answers contradict or miss the key private details.\n\n"
        f"Item: {item_name}\n"
        f"Finder's Confidential Details: {found_private_features}\n"
        f"Claimant's Original Private Note: {lost_private_features or 'None'}\n"
        f"Questions & Submitted Answers:\n{qa_pairs}\n"
    )

    try:
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=VerificationEvaluationSchema,
                temperature=0.1,
            ),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise GeminiServiceError("Gemini returned an empty response for verification evaluation.")
        parsed = VerificationEvaluationSchema.model_validate_json(raw_text)
        return parsed.model_dump()
    except (GeminiNotConfiguredError, GeminiServiceError):
        raise
    except Exception as exc:
        logger.error("Gemini verification evaluation failed: %s", exc)
        raise GeminiServiceError(f"Gemini verification evaluation failed: {exc}") from exc

