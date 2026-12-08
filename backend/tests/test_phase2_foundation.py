"""Phase 2 backend foundation tests: Auth, RBAC, Lost & Found CRUD, Privacy, Image validation."""

from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import patch

import mongomock
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.database.connection import get_db
from app.main import app
from app.middleware.auth import require_admin
from app.utils.security import hash_password

# Minimal valid 1x1 PNG bytes
VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
)


@pytest.fixture()
def mock_db():
    client = mongomock.MongoClient()
    db = client["lost_found_test"]
    db["users"].create_index("email", unique=True)
    return db


@pytest.fixture()
def client(mock_db):
    def override_get_db():
        return mock_db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register_and_login(client: TestClient, name: str, email: str, password: str = "StrongPass123!") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_health_endpoint(client: TestClient):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("ok", "degraded")


def test_register_login_and_me(client: TestClient):
    reg_data = _register_and_login(client, "Alice Student", "alice@campus.edu")
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == "alice@campus.edu"
    assert reg_data["user"]["role"] == "student"
    assert "password_hash" not in reg_data["user"]

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={"name": "Alice Two", "email": "alice@campus.edu", "password": "StrongPass123!"},
    )
    assert dup.status_code == 409

    # Wrong password returns 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "alice@campus.edu", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # Valid login
    good_login = client.post(
        "/api/auth/login",
        json={"email": "alice@campus.edu", "password": "StrongPass123!"},
    )
    assert good_login.status_code == 200
    token = good_login.json()["access_token"]

    # /api/auth/me requires valid bearer token
    no_auth = client.get("/api/auth/me")
    assert no_auth.status_code == 401

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@campus.edu"


def test_rbac_admin_guard(client: TestClient, mock_db):
    @app.get("/api/test-admin-only")
    def _admin_only_probe(_admin: dict = Depends(require_admin)):
        return {"ok": True}

    student = _register_and_login(client, "Bob Student", "bob@campus.edu")
    res_student = client.get(
        "/api/test-admin-only",
        headers={"Authorization": f"Bearer {student['access_token']}"},
    )
    assert res_student.status_code == 403

    # Seed an admin directly in DB
    mock_db["users"].insert_one(
        {
            "name": "Campus Admin",
            "email": "admin@campus.edu",
            "password_hash": hash_password("AdminPass123!"),
            "role": "admin",
            "created_at": datetime.now(timezone.utc),
        }
    )
    admin_login = client.post(
        "/api/auth/login",
        json={"email": "admin@campus.edu", "password": "AdminPass123!"},
    )
    assert admin_login.status_code == 200
    res_admin = client.get(
        "/api/test-admin-only",
        headers={"Authorization": f"Bearer {admin_login.json()['access_token']}"},
    )
    assert res_admin.status_code == 200


def test_lost_item_crud_privacy_and_validation(client: TestClient):
    alice = _register_and_login(client, "Alice", "alice2@campus.edu")
    bob = _register_and_login(client, "Bob", "bob2@campus.edu")
    alice_headers = {"Authorization": f"Bearer {alice['access_token']}"}
    bob_headers = {"Authorization": f"Bearer {bob['access_token']}"}

    # Create lost item without image
    create_resp = client.post(
        "/api/lost-items",
        headers=alice_headers,
        data={
            "item_name": "Black Nike Backpack",
            "category": "Backpack",
            "description": "Black backpack with two front compartments",
            "color": "Black",
            "brand": "Nike",
            "location": "Main Library 2nd Floor",
            "lost_at": "2026-12-08T10:00:00Z",
            "private_features": "Red carabiner keychain inside front zip pocket",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    item_id = created["id"]
    assert created["private_features"] == "Red carabiner keychain inside front zip pocket"
    assert created["status"] == "active"

    # Duplicate active submission rejected
    dup_resp = client.post(
        "/api/lost-items",
        headers=alice_headers,
        data={
            "item_name": "Black Nike Backpack",
            "category": "Backpack",
            "description": "Black backpack with two front compartments",
            "color": "Black",
            "brand": "Nike",
            "location": "Main Library 2nd Floor",
            "lost_at": "2026-12-08T10:02:00Z",
            "private_features": "Red carabiner keychain inside front zip pocket",
        },
    )
    assert dup_resp.status_code == 409

    # Privacy: Bob cannot see Alice's private_features
    bob_get = client.get(f"/api/lost-items/{item_id}", headers=bob_headers)
    assert bob_get.status_code == 200
    assert bob_get.json()["private_features"] is None

    # List pagination
    list_resp = client.get("/api/lost-items?page=1&limit=5&mine_only=true", headers=alice_headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1
    assert len(list_resp.json()["items"]) == 1

    # Bob cannot update or delete Alice's report
    bob_put = client.put(
        f"/api/lost-items/{item_id}",
        headers=bob_headers,
        data={"color": "Navy"},
    )
    assert bob_put.status_code == 403

    bob_del = client.delete(f"/api/lost-items/{item_id}", headers=bob_headers)
    assert bob_del.status_code == 403

    # Alice can update and delete
    alice_put = client.put(
        f"/api/lost-items/{item_id}",
        headers=alice_headers,
        data={"color": "Matte Black"},
    )
    assert alice_put.status_code == 200
    assert alice_put.json()["color"] == "Matte Black"

    alice_del = client.delete(f"/api/lost-items/{item_id}", headers=alice_headers)
    assert alice_del.status_code == 200
    assert alice_del.json()["deleted"] is True


def test_found_item_image_upload_and_validation(client: TestClient):
    bob = _register_and_login(client, "Bob Finder", "bobfinder@campus.edu")
    alice = _register_and_login(client, "Alice Viewer", "aliceviewer@campus.edu")
    bob_headers = {"Authorization": f"Bearer {bob['access_token']}"}
    alice_headers = {"Authorization": f"Bearer {alice['access_token']}"}

    # Reject fake image bytes
    bad_img = client.post(
        "/api/found-items",
        headers=bob_headers,
        data={
            "item_name": "Water Bottle",
            "category": "Accessories",
            "description": "Steel insulated water bottle",
            "color": "Silver",
            "location": "Science Quad",
            "found_at": "2026-12-08T11:00:00Z",
            "private_features": "Dented bottom with initials MK",
        },
        files={"image": ("fake.png", BytesIO(b"not-actually-a-png-file"), "image/png")},
    )
    assert bad_img.status_code == 400

    # Valid PNG upload (mocking Cloudinary HTTP transport inside unit test)
    with patch(
        "app.controllers.items_controller.upload_item_image",
        return_value="https://res.cloudinary.com/demo/image/upload/v1/sample.png",
    ):
        good_resp = client.post(
            "/api/found-items",
            headers=bob_headers,
            data={
                "item_name": "Black Backpack",
                "category": "Backpack",
                "description": "Black backpack found near study tables",
                "color": "Black",
                "brand": "Nike",
                "location": "Main Library",
                "found_at": "2026-12-08T11:30:00Z",
                "distinctive_features": "White logo on front",
                "private_features": "Has a red metal carabiner inside",
            },
            files={"image": ("bag.png", BytesIO(VALID_PNG_BYTES), "image/png")},
        )
    assert good_resp.status_code == 201, good_resp.text
    created = good_resp.json()
    assert created["image_url"].startswith("https://")
    assert created["private_features"] == "Has a red metal carabiner inside"

    # Privacy check: Alice cannot see finder's private_features
    alice_view = client.get(f"/api/found-items/{created['id']}", headers=alice_headers)
    assert alice_view.status_code == 200
    assert alice_view.json()["private_features"] is None

