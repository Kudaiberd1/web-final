import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("JWT_SECRET", "test-only-secret")

from app.config import settings

assert settings.test_database_url != settings.database_url, "Refusing to run tests on the main database"
assert "test" in settings.test_database_url.rsplit("/", 1)[-1], "TEST_DATABASE_URL must point at a *_test database"
settings.database_url = settings.test_database_url

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import SessionLocal, engine

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def alembic_config() -> Config:
    cfg = Config(os.path.join(BACKEND_DIR, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(BACKEND_DIR, "alembic"))
    cfg.set_main_option("sqlalchemy.url", settings.test_database_url)
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session", autouse=True)
def migrated_db():
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(alembic_config(), "head")
    yield
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables():
    yield
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE participants, meetups, users RESTART IDENTITY CASCADE"))


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def future(hours: int = 48) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def meetup_body(**overrides) -> dict:
    body = {
        "title": "Friday Catan night",
        "game": "Catan",
        "location": "Library, room 204",
        "description": "Beginners welcome",
        "starts_at": future(),
        "max_players": 4,
    }
    body.update(overrides)
    return body


@pytest.fixture
def register(client):

    def _register(name: str = "alice") -> dict:
        res = client.post(
            "/api/auth/register",
            json={"email": f"{name}@example.com", "username": name, "password": "Secret123!"},
        )
        assert res.status_code == 201, res.text
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return _register
