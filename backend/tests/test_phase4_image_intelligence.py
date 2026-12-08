"""Phase 4 Image Intelligence tests: Gemini Vision schema, text fallback, error logging, and /analyze RBAC."""

import json
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import mongomock
import pytest
from fastapi.testclient import TestClient

from app.database.connection import get_db
from app.main import app
from app.middleware.rate_limit import limiter
from app.services.gemini_service import detect_image_mime_type

VALID_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc`\x00\x00"
    b"\x00\x02\x00\x01\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
)
MINIMAL_JPEG_BYTES = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9"


@pytest.fixture()
def mock_db():
    client = mongomock.MongoClient()
    db = client["lost_found_phase4_test"]
    db["users"].create_index("email", unique=True)
    return db


@pytest.fixture()
def client(mock_db):
    limiter._storage.reset()
    app.dependency_overrides[get_db] = lambda: mock_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _auth_headers(client: TestClient, email: str, name: str = "Student") -> dict:
    resp = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": "StrongPass123!"},
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_magic_byte_mime_detection():
    assert detect_image_mime_type(VALID_PNG_BYTES) == "image/png"
    assert detect_image_mime_type(MINIMAL_JPEG_BYTES) == "image/jpeg"
    assert detect_image_mime_type(b"RIFF\x00\x00\x00\x00WEBP1234") == "image/webp"


def test_found_item_gemini_vision_extraction_and_storage(client: TestClient, mock_db):
    headers = _auth_headers(client, "finder_vision@campus.edu", "Finder")
    mock_payload = {
        "category": "Backpack",
        "color": ["Black"],
        "brand": "Nike",
        "features": ["White Nike logo", "Two front compartments", "Side water bottle pocket"],
        "description_summary": "Black backpack with white Nike logo and side pocket",
        "missing_or_uncertain": [],
    }
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(mock_payload))

    with (
        patch(
            "app.controllers.items_controller.upload_item_image",
            return_value="https://res.cloudinary.com/demo/image/upload/v1/backpack.jpg",
        ),
        patch("app.services.gemini_service._get_gemini_client", return_value=fake_client),
    ):
        resp = client.post(
            "/api/found-items",
            headers=headers,
            data={
                "item_name": "Black Nike Backpack",
                "category": "Backpack",
                "description": "Black backpack with white logo and side pocket",
                "color": "Black",
                "brand": "Nike",
                "location": "Main Library",
                "found_at": "2026-12-08T10:30:00Z",
                "distinctive_features": "White logo on front",
                "private_features": "Red carabiner inside front zip",
            },
            files={"image": ("bag.jpg", BytesIO(MINIMAL_JPEG_BYTES), "image/jpeg")},
        )

    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["workflow_status"] in ("attributes_extracted", "active_no_match", "matched", "matching_review")
    assert body["extracted_attributes"]["brand"] == "Nike"
    assert "White Nike logo" in body["extracted_attributes"]["features"]
    assert fake_client.models.generate_content.called
    # Verify both image Part and text prompt were sent
    sent_contents = fake_client.models.generate_content.call_args.kwargs["contents"]
    assert len(sent_contents) == 2

    log_entry = mock_db["workflow_logs"].find_one({"stage": "image_understanding"})
    assert log_entry is not None
    assert log_entry["status"] == "completed"


def test_lost_item_text_only_fallback_and_reanalyze_rbac(client: TestClient, mock_db):
    alice_headers = _auth_headers(client, "alice_text@campus.edu", "Alice")
    bob_headers = _auth_headers(client, "bob_other@campus.edu", "Bob")

    mock_payload = {
        "category": "Wallet",
        "color": ["Brown"],
        "brand": "Fossil",
        "features": ["Leather bifold", "Scratched corner"],
        "description_summary": "Brown leather Fossil bifold wallet with scratched corner",
        "missing_or_uncertain": ["Exact interior card count"],
    }
    fake_client = MagicMock()
    fake_client.models.generate_content.return_value = SimpleNamespace(text=json.dumps(mock_payload))

    with patch("app.services.gemini_service._get_gemini_client", return_value=fake_client):
        resp = client.post(
            "/api/lost-items",
            headers=alice_headers,
            data={
                "item_name": "Brown Leather Wallet",
                "category": "Wallet",
                "description": "Brown Fossil leather bifold wallet with a scratched bottom corner",
                "color": "Brown",
                "brand": "Fossil",
                "location": "Student Union Building",
                "lost_at": "2026-12-08T09:00:00Z",
                "private_features": "Contains library card ending in 4421",
            },
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["workflow_status"] in ("attributes_extracted", "active_no_match", "matched", "matching_review")
    assert data["extracted_attributes"]["category"] == "Wallet"
    sent_contents = fake_client.models.generate_content.call_args.kwargs["contents"]
    assert len(sent_contents) == 1  # text-only fallback

    # Bob cannot trigger /analyze on Alice's item
    forbidden = client.post(f"/api/lost-items/{data['id']}/analyze", headers=bob_headers)
    assert forbidden.status_code == 403

    # Alice can re-analyze
    with patch("app.services.gemini_service._get_gemini_client", return_value=fake_client):
        ok = client.post(f"/api/lost-items/{data['id']}/analyze", headers=alice_headers)
    assert ok.status_code == 200


def test_missing_gemini_key_logs_config_missing_without_crashing(client: TestClient, mock_db):
    headers = _auth_headers(client, "nokey@campus.edu", "NoKey")

    # Simulate missing GEMINI_API_KEY: report still saves and logs config_missing
    with patch("app.services.gemini_service.get_settings") as mock_settings:
        mock_settings.return_value.is_gemini_configured = False
        resp = client.post(
            "/api/lost-items",
            headers=headers,
            data={
                "item_name": "Silver Watch",
                "category": "Accessories",
                "description": "Silver analog wristwatch with metal strap",
                "color": "Silver",
                "location": "Sports Complex",
                "lost_at": "2026-12-08T08:00:00Z",
                "private_features": "Engraved initials AS on back",
            },
        )
    assert resp.status_code == 201
    assert resp.json()["extracted_attributes"] is None
    log_entry = mock_db["workflow_logs"].find_one({"status": "config_missing"})
    assert log_entry is not None
