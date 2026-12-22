import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Disable simulator & Gemini in unit tests for determinism
os.environ["SIMULATOR_ENABLED"] = "false"
os.environ["GEMINI_API_KEY"] = ""
os.environ["REDIS_URL"] = ""
os.environ["JWT_SECRET"] = "test-secret-key-for-krikbuzz-live-suite"

from app import database
from app.core.permissions import ROLE_ADMIN
from app.core.security import create_access_token, hash_password
from app.main import create_app
from app.models.user import User
from app.services.simulator import ensure_demo_match


@pytest.fixture()
def test_env(tmp_path: Path):
    db_file = tmp_path / "test_krikbuzz.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    database.configure_database(db_url)
    database.init_db()
    with database.db_session() as db:
        ensure_demo_match(db)

    app = create_app()
    with TestClient(app) as client:
        yield client, database.SessionLocal

    database.engine.dispose()


@pytest.fixture()
def client(test_env):
    c, _ = test_env
    return c


@pytest.fixture()
def db_session_factory(test_env):
    _, factory = test_env
    return factory


@pytest.fixture()
def fan_auth(client):
    res = client.post(
        "/api/auth/signup",
        json={"name": "Test Fan", "email": "fan@example.com", "password": "password123"},
    )
    assert res.status_code == 201
    return res.json()


@pytest.fixture()
def admin_auth(db_session_factory):
    with db_session_factory() as db:
        admin = User(
            name="Admin User",
            email="admin@example.com",
            hashed_password=hash_password("adminpass123"),
            role=ROLE_ADMIN,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        token = create_access_token(admin.id, admin.email, admin.role)
        return {"token": token, "user": {"id": admin.id, "name": admin.name, "email": admin.email, "role": admin.role}}

