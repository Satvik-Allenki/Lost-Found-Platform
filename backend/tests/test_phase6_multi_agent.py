"""Phase 6 LangGraph Multi-Agent System tests: Supervisor routing, Verification, Recovery."""

from datetime import datetime, timezone
from unittest.mock import patch

import mongomock
import pytest
from bson import ObjectId

from app.agents.recovery_agent import confirm_handover_for_match
from app.agents.supervisor import run_report_workflow, run_verification_workflow


@pytest.fixture()
def mock_db():
    client = mongomock.MongoClient()
    db = client["lost_found_phase6_test"]
    db["matches"].create_index([("lost_item_id", 1), ("found_item_id", 1)], unique=True)
    db["verifications"].create_index([("match_id", 1)], unique=True)
    db["recoveries"].create_index([("match_id", 1)], unique=True)
    return db


def _seed_users_and_items(db):
    owner_id = ObjectId()
    finder_id = ObjectId()
    admin_id = ObjectId()
    db["users"].insert_many(
        [
            {"_id": owner_id, "name": "Alice", "email": "alice@campus.edu", "role": "student"},
            {"_id": finder_id, "name": "Bob", "email": "bob@campus.edu", "role": "student"},
            {"_id": admin_id, "name": "Admin", "email": "admin@campus.edu", "role": "admin"},
        ]
    )

    lost_id = ObjectId()
    found_id = ObjectId()
    now = datetime.now(timezone.utc)

    db["lost_items"].insert_one(
        {
            "_id": lost_id,
            "user_id": owner_id,
            "item_name": "Black Nike Backpack",
            "category": "Backpack",
            "description": "Black Nike backpack with white logo and side bottle pocket",
            "color": "Black",
            "brand": "Nike",
            "image_url": None,
            "location": "Main Library",
            "lost_at": now,
            "private_features": "Red dragon keychain inside front zip pocket",
            "extracted_attributes": None,
            "embedding": None,
            "status": "active",
            "workflow_status": "pending_ai",
            "created_at": now,
        }
    )
    db["found_items"].insert_one(
        {
            "_id": found_id,
            "finder_id": finder_id,
            "item_name": "Black Nike Backpack",
            "category": "Backpack",
            "description": "Black Nike backpack with white logo",
            "color": "Black",
            "brand": "Nike",
            "image_url": "https://cdn.test/backpack.png",
            "location": "Main Library",
            "found_at": now,
            "distinctive_features": "White logo on front",
            "private_features": "Red dragon keychain inside front zip pocket",
            "extracted_attributes": None,
            "embedding": None,
            "status": "active",
            "workflow_status": "pending_ai",
            "created_at": now,
        }
    )
    return owner_id, finder_id, admin_id, lost_id, found_id


def test_langgraph_supervisor_full_happy_path(mock_db):
    owner_id, finder_id, _admin_id, lost_id, found_id = _seed_users_and_items(mock_db)

    fake_attrs = {
        "category": "Backpack",
        "color": ["Black"],
        "brand": "Nike",
        "features": ["White logo"],
        "description_summary": "Black Nike backpack",
        "missing_or_uncertain": [],
    }
    fake_questions = [
        {"id": "q1", "prompt": "What item is inside the front zip pocket?"},
        {"id": "q2", "prompt": "What color is the keychain?"},
    ]

    with (
        patch("app.agents.image_agent.extract_item_attributes", return_value=fake_attrs),
        patch("app.agents.image_agent._download_image_bytes", return_value=None),
        patch("app.agents.matching_agent._download_bytes_if_url", return_value=None),
        patch("app.services.embedding_service.encode_text", return_value=[0.9, 0.2, 0.1]),
        patch(
            "app.agents.verification_agent.generate_verification_questions",
            return_value=fake_questions,
        ),
        patch(
            "app.agents.verification_agent.evaluate_verification_answers",
            return_value={"decision": "PASS", "confidence": 96.0, "reasoning": "Exact match."},
        ),
    ):
        # 1. Run report workflow on lost item
        state_1 = run_report_workflow(report_id=str(lost_id), report_type="lost", db=mock_db)
        assert state_1.get("current_stage") == "verification_started"
        match_id = state_1.get("selected_match_id")
        assert match_id is not None
        assert state_1.get("verification_status") == "pending"

        # 2. Submit verification answers -> LangGraph routes PASS -> Recovery Coordination Agent
        state_2 = run_verification_workflow(
            match_id=match_id,
            submitted_answers={"q1": "Red dragon keychain", "q2": "Red"},
            db=mock_db,
        )
        assert state_2.get("current_stage") == "recovery_coordinated"
        assert state_2.get("verification_status") == "passed"
        assert state_2.get("recovery_status") == "pending_handover"

    # 3. Both owner and finder confirm handover
    rec_1 = confirm_handover_for_match(
        match_id=match_id, user_id=str(owner_id), user_role="student", db=mock_db
    )
    assert rec_1["recovery_status"] == "owner_confirmed"

    rec_2 = confirm_handover_for_match(
        match_id=match_id, user_id=str(finder_id), user_role="student", db=mock_db
    )
    assert rec_2["recovery_status"] == "recovered"
    assert mock_db["lost_items"].find_one({"_id": lost_id})["status"] == "recovered"
    assert mock_db["found_items"].find_one({"_id": found_id})["status"] == "recovered"
    assert mock_db["notifications"].count_documents({}) >= 4


def test_langgraph_uncertain_escalates_to_admin(mock_db):
    _owner_id, _finder_id, _admin_id, lost_id, _found_id = _seed_users_and_items(mock_db)

    with (
        patch("app.agents.image_agent.extract_item_attributes", return_value={"category": "Backpack", "color": ["Black"], "brand": "Nike", "features": [], "description_summary": "Backpack", "missing_or_uncertain": []}),
        patch("app.agents.image_agent._download_image_bytes", return_value=None),
        patch("app.agents.matching_agent._download_bytes_if_url", return_value=None),
        patch("app.services.embedding_service.encode_text", return_value=[0.9, 0.2, 0.1]),
        patch(
            "app.agents.verification_agent.generate_verification_questions",
            return_value=[{"id": "q1", "prompt": "Describe the pocket contents."}],
        ),
        patch(
            "app.agents.verification_agent.evaluate_verification_answers",
            return_value={"decision": "UNCERTAIN", "confidence": 55.0, "reasoning": "Vague answer."},
        ),
    ):
        s1 = run_report_workflow(report_id=str(lost_id), report_type="lost", db=mock_db)
        match_id_2 = s1.get("selected_match_id")
        assert match_id_2 is not None
        s2 = run_verification_workflow(
            match_id=match_id_2,
            submitted_answers={"q1": "Maybe a keychain?"},
            db=mock_db,
        )
        assert s2.get("current_stage") == "escalated_to_admin"
        assert s2.get("requires_admin_review") is True
        assert s2.get("verification_status") == "uncertain"
        assert mock_db["recoveries"].count_documents({}) == 0

