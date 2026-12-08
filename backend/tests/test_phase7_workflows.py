"""Phase 7 API tests: Verifications, Recoveries, Notifications, and Admin Review."""

from datetime import datetime, timezone
from unittest.mock import patch

import mongomock
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

from app.database.connection import get_db
from app.main import app
from app.middleware.rate_limit import limiter
from app.utils.security import hash_password


@pytest.fixture()
def mock_db():
    client = mongomock.MongoClient()
    db = client["lost_found_phase7_test"]
    db["users"].create_index("email", unique=True)
    db["matches"].create_index([("lost_item_id", 1), ("found_item_id", 1)], unique=True)
    db["verifications"].create_index([("match_id", 1)], unique=True)
    db["recoveries"].create_index([("match_id", 1)], unique=True)
    return db


@pytest.fixture()
def client(mock_db):
    limiter._storage.reset()
    app.dependency_overrides[get_db] = lambda: mock_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _register_user(client: TestClient, name: str, email: str) -> tuple[str, ObjectId]:
    r = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "StrongPass123!"},
    )
    assert r.status_code == 201
    data = r.json()
    return data["access_token"], ObjectId(data["user"]["id"])


def _seed_admin(client: TestClient, mock_db) -> str:
    mock_db["users"].insert_one(
        {
            "name": "Admin User",
            "email": "admin_p7@campus.edu",
            "password_hash": hash_password("AdminPass123!"),
            "role": "admin",
            "created_at": datetime.now(timezone.utc),
        }
    )
    r = client.post(
        "/api/auth/login",
        json={"email": "admin_p7@campus.edu", "password": "AdminPass123!"},
    )
    assert r.status_code == 200
    return r.json()["access_token"]


def _seed_match(mock_db, owner_oid: ObjectId, finder_oid: ObjectId) -> str:
    now = datetime.now(timezone.utc)
    lost_id = ObjectId()
    found_id = ObjectId()
    match_id = ObjectId()

    mock_db["lost_items"].insert_one(
        {
            "_id": lost_id,
            "user_id": owner_oid,
            "item_name": "Black Nike Backpack",
            "category": "Backpack",
            "description": "Black backpack with white logo",
            "color": "Black",
            "brand": "Nike",
            "image_url": None,
            "location": "Main Library",
            "lost_at": now,
            "private_features": "Red dragon keychain in front pocket",
            "status": "matched",
            "workflow_status": "matched",
            "created_at": now,
        }
    )
    mock_db["found_items"].insert_one(
        {
            "_id": found_id,
            "finder_id": finder_oid,
            "item_name": "Black Nike Backpack",
            "category": "Backpack",
            "description": "Black backpack with white logo",
            "color": "Black",
            "brand": "Nike",
            "image_url": "https://cdn.test/bag.png",
            "location": "Main Library",
            "found_at": now,
            "private_features": "Red dragon keychain in front pocket",
            "status": "matched",
            "workflow_status": "matched",
            "created_at": now,
        }
    )
    mock_db["matches"].insert_one(
        {
            "_id": match_id,
            "lost_item_id": lost_id,
            "found_item_id": found_id,
            "image_score": 0.0,
            "text_score": 90.0,
            "attribute_score": 95.0,
            "location_score": 100.0,
            "time_score": 100.0,
            "overall_score": 94.0,
            "match_status": "high_confidence",
            "match_reasons": ["Matching category: Backpack", "Exact location match: Main Library"],
            "created_at": now,
        }
    )
    return str(match_id)


def test_verification_recovery_and_notifications_e2e(client: TestClient, mock_db):
    owner_tok, owner_oid = _register_user(client, "Alice", "alice_p7@campus.edu")
    finder_tok, finder_oid = _register_user(client, "Bob", "bob_p7@campus.edu")
    owner_h = {"Authorization": f"Bearer {owner_tok}"}
    finder_h = {"Authorization": f"Bearer {finder_tok}"}

    match_id = _seed_match(mock_db, owner_oid, finder_oid)

    with (
        patch(
            "app.agents.verification_agent.generate_verification_questions",
            return_value=[{"id": "q1", "prompt": "What keychain is inside the front pocket?"}],
        ),
        patch(
            "app.agents.verification_agent.evaluate_verification_answers",
            return_value={"decision": "PASS", "confidence": 95.0, "reasoning": "Correct keychain."},
        ),
    ):
        start_r = client.post(f"/api/verifications/{match_id}/start", headers=owner_h)
        assert start_r.status_code == 200
        assert start_r.json()["verification_status"] == "pending"

        submit_r = client.post(
            f"/api/verifications/{match_id}/submit",
            headers=owner_h,
            json={"answers": {"q1": "Red dragon keychain"}},
        )
        assert submit_r.status_code == 200
        assert submit_r.json()["verification_status"] == "passed"

    # Both users see recovery record
    recs = client.get("/api/recoveries", headers=owner_h).json()
    assert len(recs) == 1
    assert recs[0]["recovery_status"] == "pending_handover"

    # Dual confirmation flow
    c1 = client.post(f"/api/recoveries/{match_id}/confirm", headers=owner_h, json={})
    assert c1.status_code == 200
    assert c1.json()["recovery_status"] == "owner_confirmed"

    c2 = client.post(f"/api/recoveries/{match_id}/confirm", headers=finder_h, json={})
    assert c2.status_code == 200
    assert c2.json()["recovery_status"] == "recovered"

    # Notifications & mark read
    notifs = client.get("/api/notifications", headers=owner_h).json()
    assert len(notifs) >= 2
    read_r = client.patch(f"/api/notifications/{notifs[0]['id']}/read", headers=owner_h)
    assert read_r.status_code == 200
    assert read_r.json()["read_status"] is True

    # Finder cannot mark owner's notification read
    forbid_read = client.patch(f"/api/notifications/{notifs[0]['id']}/read", headers=finder_h)
    assert forbid_read.status_code == 403


def test_admin_review_and_analytics_endpoints(client: TestClient, mock_db):
    owner_tok, owner_oid = _register_user(client, "Alice", "alice_adm@campus.edu")
    _finder_tok, finder_oid = _register_user(client, "Bob", "bob_adm@campus.edu")
    admin_tok = _seed_admin(client, mock_db)
    owner_h = {"Authorization": f"Bearer {owner_tok}"}
    admin_h = {"Authorization": f"Bearer {admin_tok}"}

    # Student blocked from admin routes
    assert client.get("/api/admin/dashboard", headers=owner_h).status_code == 403

    match_id = _seed_match(mock_db, owner_oid, finder_oid)
    with (
        patch(
            "app.agents.verification_agent.generate_verification_questions",
            return_value=[{"id": "q1", "prompt": "What keychain is inside?"}],
        ),
        patch(
            "app.agents.verification_agent.evaluate_verification_answers",
            return_value={"decision": "UNCERTAIN", "confidence": 52.0, "reasoning": "Partial answer."},
        ),
    ):
        client.post(f"/api/verifications/{match_id}/start", headers=owner_h)
        client.post(
            f"/api/verifications/{match_id}/submit",
            headers=owner_h,
            json={"answers": {"q1": "A red keychain"}},
        )

    dash = client.get("/api/admin/dashboard", headers=admin_h)
    assert dash.status_code == 200
    assert dash.json()["uncertain_verifications"] == 1

    uncertain = client.get("/api/admin/verifications?status=uncertain", headers=admin_h).json()
    assert len(uncertain) == 1
    assert uncertain[0]["found_private_features"] == "Red dragon keychain in front pocket"

    review_r = client.post(
        f"/api/admin/verifications/{uncertain[0]['id']}/review",
        headers=admin_h,
        json={"decision": "approve", "notes": "Student described dragon keychain accurately."},
    )
    assert review_r.status_code == 200
    assert review_r.json()["verification_status"] == "admin_approved"

    # Recovery was initiated automatically upon admin approval
    assert mock_db["recoveries"].count_documents({}) == 1

