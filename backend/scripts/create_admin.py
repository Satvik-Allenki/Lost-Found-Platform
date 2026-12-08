"""CLI utility to create or promote an administrator user in MongoDB Atlas."""

import argparse
from datetime import datetime, timezone

from app.database.connection import mongo_manager
from app.utils.security import hash_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Create or promote an admin user.")
    parser.add_argument("--name", required=True, help="Admin full name")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--password", required=True, help="Admin password (min 8 chars)")
    args = parser.parse_args()

    mongo_manager.connect()
    db = mongo_manager.db
    if db is None:
        raise SystemExit("Failed to connect to MongoDB Atlas. Check MONGODB_URI in backend/.env.")

    email = args.email.strip().lower()
    existing = db["users"].find_one({"email": email})
    if existing:
        db["users"].update_one(
            {"_id": existing["_id"]},
            {"$set": {"role": "admin", "password_hash": hash_password(args.password)}},
        )
        print(f"Promoted existing user '{email}' to admin.")
    else:
        db["users"].insert_one(
            {
                "name": args.name.strip(),
                "email": email,
                "password_hash": hash_password(args.password),
                "role": "admin",
                "created_at": datetime.now(timezone.utc),
            }
        )
        print(f"Created new admin user '{email}'.")
    mongo_manager.close()


if __name__ == "__main__":
    main()

