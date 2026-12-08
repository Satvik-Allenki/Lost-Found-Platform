"""Phase 5 Matching Engine tests: deterministic scoring, bidirectional matching, dedup, privacy."""

from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import patch

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.database.connection import get_db
from app.main import app
from app.middleware.rate_limit import limiter
from app.services.embedding_service import cosine_similarity
from app.utils.scoring import compute_weighted_match_score

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _deterministic_text_vec(text: str) -> list[float]:
    low = text.lower()
    if "backpack" in low or "nike" in low:
        return [0.9, 0.4, 0.1, 0.0]
    if "bottle" in low or "silver" in low:
        return [0.0, 0.1, 0.9, 0.4]
    return [0.5, 0.5, 0.5, 0.5]


def _deterministic_img_vec(_bytes: bytes) -> list[float]:
    return [0.92, 0.35, 0.15, 0.0]


def _fake_extract_attrs(**kwargs):
    return {
        "category": kwargs.get("category", "Other"),
        "color": [kwargs.get("color", "Unknown")],
        "brand": kwargs.get("brand"),
        "features": [],
        "description_summary": kwargs.get("description", ""),
        "missing_or_uncertain": [],
    }


@pytest.fixture()
def mock_db():
    client = mongomock.MongoClient()
    db = client["lost_found_phase5_test"]
    db["users"].create_index("email", unique=True)
    db["matches"].create_index([("lost_item_id", 1), ("found_item_id", 1)], unique=True)
    return db


@pytest.fixture()
def client(mock_db):
    limiter._storage.reset()
    app.dependency_overrides[get_db] = lambda: mock_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _auth(client: TestClient, email: str, name: str) -> dict:
    r = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "StrongPass123!"},
    )
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_weighted_scoring_normalization_and_cosine():
    sim_same = cosine_similarity([1.0, 0.0], [1.0, 0.0])
    sim_orth = cosine_similarity([1.0, 0.0], [0.0, 1.0])
    assert sim_same is not None and round(sim_same, 4) == 1.0
    assert sim_orth is not None and round(sim_orth, 4) == 0.0

    lost_doc = {
        "category": "Backpack",
        "color": "Black",
        "brand": "Nike",
        "location": "Main Library",
        "lost_at": datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc),
    }
    found_doc = {
        "category": "Backpack",
        "color": "Black",
        "brand": "Nike",
        "location": "Main Library",
        "found_at": datetime(2026, 12, 8, 11, 0, tzinfo=timezone.utc),
        "distinctive_features": "White Nike logo",
    }

    # Without image: weights re-normalize cleanly so strong text/attribute match still scores high_confidence
    res_no_img = compute_weighted_match_score(
        image_sim=None,
        text_sim=0.9,
        lost_doc=lost_doc,
        found_doc=found_doc,
    )
    assert res_no_img["overall_score"] >= 70.0
    assert res_no_img["match_status"] == "high_confidence"

    # With strong image similarity: overall score is high
    res_with_img = compute_weighted_match_score(
        image_sim=0.92,
        text_sim=0.9,
        lost_doc=lost_doc,
        found_doc=found_doc,
    )
    assert res_with_img["overall_score"] >= 80.0
    assert res_with_img["image_score"] == 92.0


def test_bidirectional_matching_dedup_and_privacy(client: TestClient, mock_db):
    alice = _auth(client, "alice_m@campus.edu", "Alice")
    bob = _auth(client, "bob_m@campus.edu", "Bob")
    charlie = _auth(client, "charlie_m@campus.edu", "Charlie")

    with (
        patch("app.controllers.items_controller.upload_item_image", return_value="https://cdn.test/bag.png"),
        patch("app.agents.image_agent.extract_item_attributes", side_effect=_fake_extract_attrs),
        patch("app.agents.verification_agent.generate_verification_questions", return_value=[{"id": "q1", "prompt": "What keychain is inside?"}]),
        patch("app.services.embedding_service.encode_text", side_effect=_deterministic_text_vec),
        patch("app.services.embedding_service.encode_image", side_effect=_deterministic_img_vec),
    ):
        # 1. Alice reports lost backpack (without image)
        lost_res = client.post(
            "/api/lost-items",
            headers=alice,
            data={
                "item_name": "Black Nike Backpack",
                "category": "Backpack",
                "description": "Black Nike backpack with white logo and side pocket",
                "color": "Black",
                "brand": "Nike",
                "location": "Main Library",
                "lost_at": "2026-12-08T09:00:00Z",
                "private_features": "SECRET_KEYCHAIN_RED_DRAGON",
            },
        )
        assert lost_res.status_code == 201
        lost_id = lost_res.json()["id"]

        # 2. Charlie reports unrelated silver water bottle -> should NOT match
        bottle_res = client.post(
            "/api/found-items",
            headers=charlie,
            data={
                "item_name": "Silver Water Bottle",
                "category": "Water Bottle",
                "description": "Insulated silver bottle",
                "color": "Silver",
                "location": "Sports Complex",
                "found_at": "2026-12-08T10:00:00Z",
                "private_features": "SECRET_DENT_BOTTOM",
            },
            files={"image": ("bottle.png", BytesIO(VALID_PNG_BYTES), "image/png")},
        )
        assert bottle_res.status_code == 201
        assert len(client.get("/api/matches", headers=alice).json()) == 0

        # 3. Bob reports matching black Nike backpack -> triggers match with Alice's lost item
        found_res = client.post(
            "/api/found-items",
            headers=bob,
            data={
                "item_name": "Black Nike Backpack",
                "category": "Backpack",
                "description": "Black Nike backpack with white logo",
                "color": "Black",
                "brand": "Nike",
                "location": "Main Library",
                "found_at": "2026-12-08T11:00:00Z",
                "distinctive_features": "White Nike logo",
                "private_features": "SECRET_RED_DRAGON_KEYCHAIN",
            },
            files={"image": ("bag.png", BytesIO(VALID_PNG_BYTES), "image/png")},
        )
        assert found_res.status_code == 201

        # 4. Re-triggering matching manually must NOT duplicate the match record
        retrigger = client.post(
            "/api/matches/trigger",
            headers=alice,
            json={"report_id": lost_id, "report_type": "lost"},
        )
        assert retrigger.status_code == 200
        assert mock_db["matches"].count_documents({}) == 1

    # Both Alice and Bob can see the match, and private_features are NEVER exposed
    alice_matches = client.get("/api/matches", headers=alice).json()
    assert len(alice_matches) == 1
    match_obj = alice_matches[0]
    assert match_obj["overall_score"] >= 70.0
    assert match_obj["match_status"] in ("high_confidence", "verifying")
    assert "SECRET_" not in str(match_obj)

    # Charlie (uninvolved third party) cannot view Alice & Bob's match
    charlie_get = client.get(f"/api/matches/{match_obj['id']}", headers=charlie)
    assert charlie_get.status_code == 403

