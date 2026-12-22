"""
CLI utility to securely create or promote an admin user without exposing admin signup publicly.

Usage:
    python -m app.scripts.init_admin --email admin@example.com --password StrongPassword! --name "Match Admin"
"""
import argparse
import os
import sys

from sqlalchemy import func

from app.core.permissions import ROLE_ADMIN
from app.core.security import hash_password
from app.database import db_session, init_db
from app.models.user import User


def main() -> int:
    parser = argparse.ArgumentParser(description="Create or promote a Krikbuzz Live admin account.")
    parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL", ""), help="Admin email address")
    parser.add_argument("--password", default=os.getenv("ADMIN_PASSWORD", ""), help="Admin password")
    parser.add_argument("--name", default=os.getenv("ADMIN_NAME", "Match Admin"), help="Admin display name")
    args = parser.parse_args()

    email = args.email.strip().lower()
    password = args.password
    name = args.name.strip() or "Match Admin"

    if not email or not password:
        print("Error: --email and --password (or ADMIN_EMAIL / ADMIN_PASSWORD env vars) are required.", file=sys.stderr)
        return 1

    if len(password) < 6:
        print("Error: Admin password must be at least 6 characters.", file=sys.stderr)
        return 1

    init_db()
    with db_session() as db:
        existing = db.query(User).filter(func.lower(User.email) == email).first()
        if existing:
            existing.role = ROLE_ADMIN
            existing.hashed_password = hash_password(password)
            existing.name = name
            db.commit()
            print(f"Updated existing user '{email}' to admin role.")
        else:
            user = User(
                name=name,
                email=email,
                hashed_password=hash_password(password),
                role=ROLE_ADMIN,
            )
            db.add(user)
            db.commit()
            print(f"Created admin user '{email}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

