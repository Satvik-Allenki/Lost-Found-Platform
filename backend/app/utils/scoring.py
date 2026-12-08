"""Deterministic weighted similarity scoring for lost and found item matching."""

from datetime import datetime, timezone
from typing import Any, Optional


def _normalize_str(val: Optional[str]) -> str:
    return (val or "").strip().lower()


def _tokenize(text: str) -> set[str]:
    cleaned = "".join(ch if ch.isalnum() else " " for ch in text.lower())
    return {tok for tok in cleaned.split() if len(tok) > 1}


def score_attributes(lost_doc: dict[str, Any], found_doc: dict[str, Any]) -> tuple[float, list[str]]:
    """Compare category, color, brand, and extracted features deterministically (0-100)."""
    reasons: list[str] = []
    score = 0.0

    # 1. Category (40 pts)
    lost_cat = _normalize_str(lost_doc.get("category"))
    found_cat = _normalize_str(found_doc.get("category"))
    if lost_cat and lost_cat == found_cat:
        score += 40.0
        reasons.append(f"Matching category: {found_doc.get('category')}")
    elif lost_cat and found_cat and (lost_cat in found_cat or found_cat in lost_cat):
        score += 25.0
        reasons.append("Closely related item category")

    # 2. Color (25 pts)
    lost_colors = {_normalize_str(lost_doc.get("color"))}
    found_colors = {_normalize_str(found_doc.get("color"))}
    lost_ext = lost_doc.get("extracted_attributes") or {}
    found_ext = found_doc.get("extracted_attributes") or {}
    lost_colors.update(_normalize_str(c) for c in lost_ext.get("color", []) if c)
    found_colors.update(_normalize_str(c) for c in found_ext.get("color", []) if c)
    lost_colors.discard("")
    found_colors.discard("")

    if lost_colors & found_colors:
        score += 25.0
        reasons.append(f"Matching color ({', '.join(sorted(lost_colors & found_colors))})")

    # 3. Brand (20 pts)
    lost_brand = _normalize_str(lost_doc.get("brand") or lost_ext.get("brand"))
    found_brand = _normalize_str(found_doc.get("brand") or found_ext.get("brand"))
    if lost_brand and found_brand:
        if lost_brand == found_brand:
            score += 20.0
            reasons.append(f"Matching brand: {found_doc.get('brand') or found_ext.get('brand')}")
    elif not lost_brand and not found_brand:
        score += 10.0  # Neutral when neither specifies brand

    # 4. Distinctive features token overlap (15 pts)
    lost_feat_tokens = _tokenize(" ".join(lost_ext.get("features", [])))
    found_feat_tokens = _tokenize(
        " ".join(found_ext.get("features", [])) + " " + (found_doc.get("distinctive_features") or "")
    )
    if lost_feat_tokens and found_feat_tokens:
        overlap = len(lost_feat_tokens & found_feat_tokens) / len(lost_feat_tokens | found_feat_tokens)
        score += round(overlap * 15.0, 2)
        if overlap >= 0.25:
            reasons.append("Shared distinctive visual features")

    return min(100.0, round(score, 2)), reasons


def score_location(lost_loc: str, found_loc: str) -> tuple[float, Optional[str]]:
    """Score campus location proximity (0-100)."""
    a = _normalize_str(lost_loc)
    b = _normalize_str(found_loc)
    if not a or not b:
        return 30.0, None
    if a == b:
        return 100.0, f"Exact location match: {found_loc}"
    if a in b or b in a:
        return 85.0, f"Nearby location: {found_loc}"

    tok_a = _tokenize(a)
    tok_b = _tokenize(b)
    if tok_a and tok_b:
        jaccard = len(tok_a & tok_b) / len(tok_a | tok_b)
        if jaccard > 0:
            pts = round(40.0 + jaccard * 50.0, 2)
            return pts, f"Same campus zone ({found_loc})"

    return 20.0, None


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def score_time(lost_at: datetime, found_at: datetime) -> tuple[float, Optional[str]]:
    """Score temporal compatibility between lost_at and found_at (0-100)."""
    lost_utc = _ensure_utc(lost_at)
    found_utc = _ensure_utc(found_at)
    diff_hours = (found_utc - lost_utc).total_seconds() / 3600.0

    # Allow slight +/- 2h reporting approximation; item found after lost is expected
    if -2.0 <= diff_hours <= 24.0:
        return 100.0, "Found within 24 hours of loss"
    if -2.0 <= diff_hours <= 72.0:
        return 80.0, "Found within 3 days of loss"
    if -2.0 <= diff_hours <= 168.0:
        return 60.0, "Found within 1 week of loss"
    if diff_hours > 168.0 and diff_hours <= 720.0:
        return 35.0, "Found within 30 days of loss"
    if diff_hours < -24.0:
        return 15.0, None
    return 20.0, None


def compute_weighted_match_score(
    *,
    image_sim: Optional[float],
    text_sim: Optional[float],
    lost_doc: dict[str, Any],
    found_doc: dict[str, Any],
) -> dict[str, Any]:
    """Compute weighted 0-100 match confidence and public-safe explanation reasons."""
    image_score = round(image_sim * 100.0, 2) if image_sim is not None else None
    text_score = round((text_sim if text_sim is not None else 0.0) * 100.0, 2)
    attr_score, reasons = score_attributes(lost_doc, found_doc)
    loc_score, loc_reason = score_location(lost_doc.get("location", ""), found_doc.get("location", ""))
    time_score, time_reason = score_time(lost_doc["lost_at"], found_doc["found_at"])

    if loc_reason:
        reasons.append(loc_reason)
    if time_reason:
        reasons.append(time_reason)
    if text_score >= 65.0:
        reasons.append(f"High description similarity ({round(text_score)}%)")
    if image_score is not None and image_score >= 65.0:
        reasons.append(f"Strong visual similarity ({round(image_score)}%)")

    if image_score is not None:
        overall = (
            0.35 * image_score
            + 0.25 * text_score
            + 0.20 * attr_score
            + 0.10 * loc_score
            + 0.10 * time_score
        )
    else:
        # Re-normalize weights when lost item has no image so valid matches are not capped at 65
        overall = (
            (0.25 / 0.65) * text_score
            + (0.20 / 0.65) * attr_score
            + (0.10 / 0.65) * loc_score
            + (0.10 / 0.65) * time_score
        )

    overall_rounded = round(max(0.0, min(100.0, overall)), 2)

    if overall_rounded >= 70.0:
        match_status = "high_confidence"
    elif overall_rounded >= 50.0:
        match_status = "medium_confidence"
    else:
        match_status = "low_confidence"

    return {
        "image_score": image_score if image_score is not None else 0.0,
        "text_score": text_score,
        "attribute_score": attr_score,
        "location_score": loc_score,
        "time_score": time_score,
        "overall_score": overall_rounded,
        "match_status": match_status,
        "match_reasons": reasons,
    }

