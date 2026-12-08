"""MongoDB Atlas connection manager and collection index setup."""

import logging
from typing import Optional

import certifi
from fastapi import HTTPException, status
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import get_settings

logger = logging.getLogger(__name__)


class MongoManager:
    """Manages PyMongo client lifecycle and database indexes."""

    client: Optional[MongoClient] = None
    db: Optional[Database] = None

    def connect(self) -> None:
        settings = get_settings()
        if not settings.is_mongodb_configured:
            logger.warning(
                "MONGODB_URI is not configured. Set MONGODB_URI in backend/.env to connect to MongoDB Atlas."
            )
            return

        if self.client is not None:
            return

        try:
            kwargs: dict = {
                "serverSelectionTimeoutMS": 5000,
                "connectTimeoutMS": 10000,
            }
            if settings.mongodb_uri.startswith("mongodb+srv://") or "tls=true" in settings.mongodb_uri.lower():
                kwargs["tlsCAFile"] = certifi.where()

            self.client = MongoClient(settings.mongodb_uri, **kwargs)
            self.db = self.client[settings.mongodb_db_name]
            self.client.admin.command("ping")
            self.ensure_indexes()
            logger.info("Connected to MongoDB Atlas database '%s'.", settings.mongodb_db_name)
        except PyMongoError as exc:
            logger.error("Failed to connect to MongoDB Atlas: %s", exc)
            self.client = None
            self.db = None

    def close(self) -> None:
        if self.client is not None:
            self.client.close()
            self.client = None
            self.db = None
            logger.info("Closed MongoDB connection.")

    def ping(self) -> bool:
        if self.client is None:
            return False
        try:
            self.client.admin.command("ping")
            return True
        except PyMongoError:
            return False

    def ensure_indexes(self) -> None:
        """Create required indexes across all collections."""
        if self.db is None:
            return

        # users
        self.db["users"].create_index([("email", ASCENDING)], unique=True, name="uniq_user_email")

        # lost_items
        self.db["lost_items"].create_index(
            [("status", ASCENDING), ("category", ASCENDING)],
            name="idx_lost_status_category",
        )
        self.db["lost_items"].create_index(
            [("user_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_lost_user_created",
        )

        # found_items
        self.db["found_items"].create_index(
            [("status", ASCENDING), ("category", ASCENDING)],
            name="idx_found_status_category",
        )
        self.db["found_items"].create_index(
            [("finder_id", ASCENDING), ("created_at", DESCENDING)],
            name="idx_found_finder_created",
        )

        # matches (prevent duplicate lost/found match pairs)
        self.db["matches"].create_index(
            [("lost_item_id", ASCENDING), ("found_item_id", ASCENDING)],
            unique=True,
            name="uniq_lost_found_pair",
        )
        self.db["matches"].create_index(
            [("match_status", ASCENDING), ("created_at", DESCENDING)],
            name="idx_match_status_created",
        )

        # verifications
        self.db["verifications"].create_index(
            [("match_id", ASCENDING)],
            unique=True,
            name="uniq_verification_match",
        )
        self.db["verifications"].create_index(
            [("user_id", ASCENDING), ("verification_status", ASCENDING)],
            name="idx_verification_user_status",
        )

        # notifications
        self.db["notifications"].create_index(
            [("user_id", ASCENDING), ("read_status", ASCENDING), ("created_at", DESCENDING)],
            name="idx_notification_user_read",
        )

        # recoveries
        self.db["recoveries"].create_index(
            [("match_id", ASCENDING)],
            unique=True,
            name="uniq_recovery_match",
        )
        self.db["recoveries"].create_index(
            [("owner_id", ASCENDING), ("recovery_status", ASCENDING)],
            name="idx_recovery_owner_status",
        )
        self.db["recoveries"].create_index(
            [("finder_id", ASCENDING), ("recovery_status", ASCENDING)],
            name="idx_recovery_finder_status",
        )

        # workflow_logs
        self.db["workflow_logs"].create_index(
            [("status", ASCENDING), ("created_at", DESCENDING)],
            name="idx_workflow_status_created",
        )


mongo_manager = MongoManager()


def get_db() -> Database:
    """FastAPI dependency returning active MongoDB database instance."""
    if mongo_manager.db is None:
        mongo_manager.connect()
    if mongo_manager.db is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Database is not connected. Configure MONGODB_URI in backend/.env "
                "with a valid MongoDB Atlas connection string."
            ),
        )
    return mongo_manager.db

