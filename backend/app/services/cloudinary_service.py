"""Cloudinary media upload service."""

import logging
from io import BytesIO

import cloudinary
import cloudinary.uploader
from fastapi import HTTPException, status

from app.config import get_settings

logger = logging.getLogger(__name__)


def _configure_cloudinary() -> None:
    settings = get_settings()
    if not settings.is_cloudinary_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Cloudinary is not configured. Set CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET in backend/.env."
            ),
        )
    cloudinary.config(
        cloud_name=settings.cloudinary_cloud_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True,
    )


def upload_item_image(image_bytes: bytes, folder: str = "lost-found-detective/items") -> str:
    """Upload validated image bytes to Cloudinary and return secure HTTPS URL."""
    _configure_cloudinary()
    try:
        result = cloudinary.uploader.upload(
            BytesIO(image_bytes),
            folder=folder,
            resource_type="image",
        )
        secure_url = result.get("secure_url")
        if not secure_url:
            raise RuntimeError("Cloudinary upload succeeded without returning secure_url.")
        return secure_url
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Cloudinary image upload failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to upload item image to cloud storage.",
        ) from exc

