"""Embedding service using Sentence Transformers (text) and CLIP (images)."""

import logging
import math
import os
from io import BytesIO
from typing import Any, Optional

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from PIL import Image
from pymongo.database import Database

logger = logging.getLogger(__name__)

_text_model = None
_clip_model = None


def get_text_model():
    """Lazy-load SentenceTransformer text embedding model."""
    global _text_model
    if _text_model is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading SentenceTransformer text model 'all-MiniLM-L6-v2'...")
        _text_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _text_model


def get_clip_model():
    """Lazy-load CLIP image embedding model via SentenceTransformer."""
    global _clip_model
    if _clip_model is None:
        from sentence_transformers import SentenceTransformer

        logger.info("Loading CLIP image model 'clip-ViT-B-32'...")
        _clip_model = SentenceTransformer("clip-ViT-B-32")
    return _clip_model


def encode_text(text: str) -> list[float]:
    """Generate a normalized dense vector for item description text."""
    model = get_text_model()
    vec = model.encode(text, normalize_embeddings=True)
    return [float(x) for x in vec]


def encode_image(image_bytes: bytes) -> list[float]:
    """Generate a normalized CLIP image embedding from raw image bytes."""
    model = get_clip_model()
    with Image.open(BytesIO(image_bytes)) as img:
        rgb_image = img.convert("RGB")
        vec = model.encode(rgb_image, normalize_embeddings=True)
    return [float(x) for x in vec]


def cosine_similarity(vec_a: Optional[list[float]], vec_b: Optional[list[float]]) -> Optional[float]:
    """Compute cosine similarity clamped to [0.0, 1.0]. Returns None if either vector is missing."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return None
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, sim))


def build_item_embedding_text(item_doc: dict[str, Any]) -> str:
    """Build public-safe text representation for semantic embedding (never includes private_features)."""
    parts = [
        item_doc.get("item_name", ""),
        item_doc.get("category", ""),
        item_doc.get("color", ""),
        item_doc.get("brand") or "",
        item_doc.get("description", ""),
        item_doc.get("distinctive_features") or "",
    ]
    extracted = item_doc.get("extracted_attributes") or {}
    if isinstance(extracted, dict):
        if extracted.get("description_summary"):
            parts.append(str(extracted["description_summary"]))
        if extracted.get("features"):
            parts.extend(str(f) for f in extracted["features"])
    return " ".join(p.strip() for p in parts if p and str(p).strip())


def compute_and_store_embeddings(
    *,
    item_doc: dict[str, Any],
    report_type: str,
    db: Database,
    image_bytes: Optional[bytes] = None,
) -> dict[str, list[float]]:
    """Compute text and (when available) image embeddings and persist to MongoDB."""
    collection_name = "lost_items" if report_type == "lost" else "found_items"
    existing = item_doc.get("embedding") or {}
    embeddings: dict[str, list[float]] = dict(existing) if isinstance(existing, dict) else {}

    if not embeddings.get("text"):
        text_input = build_item_embedding_text(item_doc)
        if text_input:
            embeddings["text"] = encode_text(text_input)

    if not embeddings.get("image") and image_bytes:
        try:
            embeddings["image"] = encode_image(image_bytes)
        except Exception as exc:
            logger.warning("Could not compute CLIP image embedding: %s", exc)

    if embeddings:
        db[collection_name].update_one(
            {"_id": item_doc["_id"]},
            {"$set": {"embedding": embeddings}},
        )

    return embeddings

