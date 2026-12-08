"""Agent 2: Intelligent Matching Agent using CLIP, Sentence Transformers, and deterministic scoring."""

import logging
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.services.embedding_service import compute_and_store_embeddings, cosine_similarity
from app.utils.scoring import compute_weighted_match_score

logger = logging.getLogger(__name__)


def _download_bytes_if_url(url: Optional[str]) -> Optional[bytes]:
    if not url:
        return None
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.content
    except Exception as exc:
        logger.warning("Failed to fetch image from %s for embedding: %s", url, exc)
        return None


def _ensure_embeddings(
    doc: dict[str, Any],
    report_type: str,
    db: Database,
    image_bytes: Optional[bytes] = None,
) -> dict[str, list[float]]:
    existing = doc.get("embedding") or {}
    needs_text = not existing.get("text")
    needs_image = bool(doc.get("image_url") or image_bytes) and not existing.get("image")

    if not needs_text and not needs_image:
        return existing

    resolved_bytes = image_bytes
    if needs_image and resolved_bytes is None:
        resolved_bytes = _download_bytes_if_url(doc.get("image_url"))

    return compute_and_store_embeddings(
        item_doc=doc,
        report_type=report_type,
        db=db,
        image_bytes=resolved_bytes,
    )


def run_matching_for_report(
    *,
    report_doc: dict[str, Any],
    report_type: str,
    db: Database,
    image_bytes: Optional[bytes] = None,
    min_candidate_score: float = 50.0,
) -> list[dict[str, Any]]:
    """Compare a lost/found report against active opposite-type reports and persist candidate matches."""
    source_collection = "lost_items" if report_type == "lost" else "found_items"
    target_collection = "found_items" if report_type == "lost" else "lost_items"
    target_type = "found" if report_type == "lost" else "lost"

    try:
        source_emb = _ensure_embeddings(report_doc, report_type, db, image_bytes=image_bytes)
        candidates = list(db[target_collection].find({"status": "active"}))

        scored_matches: list[dict[str, Any]] = []
        for candidate in candidates:
            target_emb = _ensure_embeddings(candidate, target_type, db)

            lost_doc = report_doc if report_type == "lost" else candidate
            found_doc = candidate if report_type == "lost" else report_doc
            lost_emb = source_emb if report_type == "lost" else target_emb
            found_emb = target_emb if report_type == "lost" else source_emb

            image_sim = cosine_similarity(lost_emb.get("image"), found_emb.get("image"))
            text_sim = cosine_similarity(lost_emb.get("text"), found_emb.get("text"))

            score_data = compute_weighted_match_score(
                image_sim=image_sim,
                text_sim=text_sim,
                lost_doc=lost_doc,
                found_doc=found_doc,
            )

            if score_data["overall_score"] < min_candidate_score:
                continue

            match_doc = {
                "lost_item_id": lost_doc["_id"],
                "found_item_id": found_doc["_id"],
                **score_data,
                "created_at": datetime.now(timezone.utc),
            }

            existing = db["matches"].find_one(
                {"lost_item_id": lost_doc["_id"], "found_item_id": found_doc["_id"]}
            )
            if existing:
                scored_matches.append(existing)
                continue

            try:
                res = db["matches"].insert_one(match_doc)
                match_doc["_id"] = res.inserted_id
                scored_matches.append(match_doc)
            except DuplicateKeyError:
                dup = db["matches"].find_one(
                    {"lost_item_id": lost_doc["_id"], "found_item_id": found_doc["_id"]}
                )
                if dup:
                    scored_matches.append(dup)

        scored_matches.sort(key=lambda m: m["overall_score"], reverse=True)

        if any(m["match_status"] == "high_confidence" for m in scored_matches):
            db[source_collection].update_one(
                {"_id": report_doc["_id"]},
                {"$set": {"workflow_status": "matched", "status": "matched"}},
            )
        elif scored_matches:
            db[source_collection].update_one(
                {"_id": report_doc["_id"]},
                {"$set": {"workflow_status": "matching_review"}},
            )
        else:
            db[source_collection].update_one(
                {"_id": report_doc["_id"]},
                {"$set": {"workflow_status": "active_no_match"}},
            )

        db["workflow_logs"].insert_one(
            {
                "report_id": report_doc["_id"],
                "report_type": report_type,
                "stage": "matching",
                "status": "completed",
                "error_message": None,
                "retry_count": 0,
                "created_at": datetime.now(timezone.utc),
            }
        )
        return scored_matches

    except Exception as exc:
        logger.error("Matching agent failed for %s (%s): %s", report_doc.get("_id"), report_type, exc)
        db["workflow_logs"].insert_one(
            {
                "report_id": report_doc.get("_id"),
                "report_type": report_type,
                "stage": "matching",
                "status": "failed",
                "error_message": str(exc),
                "retry_count": 0,
                "created_at": datetime.now(timezone.utc),
            }
        )
        return []

