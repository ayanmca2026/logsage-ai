"""Shared Pytest fixtures providing an isolated SQLite database and TestClient."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
try:
    import faiss  # noqa: F401 - Load FAISS native OpenMP DLL before scikit-learn/numpy on Windows
except Exception:
    pass

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"

for p in (str(REPO_ROOT), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.fixture(scope="session")
def test_dirs(tmp_path_factory):
    base = tmp_path_factory.mktemp("logsage_test")
    uploads = base / "uploads"
    reports = base / "reports"
    faiss_idx = base / "faiss_index"
    uploads.mkdir()
    reports.mkdir()
    faiss_idx.mkdir()
    db_file = base / "test_logsage.db"
    return {
        "base": base,
        "uploads": uploads,
        "reports": reports,
        "faiss": faiss_idx,
        "db_url": f"sqlite:///{db_file.as_posix()}",
    }


@pytest.fixture(scope="session")
def test_engine(test_dirs):
    os.environ["ENVIRONMENT"] = "test"
    os.environ["SECRET_KEY"] = "test-secret-key-for-logsage-pytest-suite-min-32-chars"
    os.environ["DATABASE_URL"] = test_dirs["db_url"]
    os.environ["UPLOAD_DIR"] = str(test_dirs["uploads"])
    os.environ["REPORT_DIR"] = str(test_dirs["reports"])
    os.environ["FAISS_INDEX_DIR"] = str(test_dirs["faiss"])
    os.environ["LLM_PROVIDER"] = "disabled"
    os.environ["LLM_API_KEY"] = ""
    os.environ["EMBEDDING_MODEL_NAME"] = "hash"

    from app.core.config import get_settings
    from app.db.database import Base, build_engine
    import app.models  # noqa: F401

    get_settings.cache_clear()
    engine = build_engine(test_dirs["db_url"])

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(test_engine):
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    from app.db.database import Base

    # Reset tables cleanly between tests for complete isolation
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session, test_engine):
    from app.core.config import get_settings
    from app.db.session import get_db
    from app.main import create_app
    from app.rag.retriever import get_vector_store

    get_settings.cache_clear()
    get_vector_store.cache_clear()

    app = create_app()

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_and_login(
    client: TestClient,
    email: str = "engineer@logsage.test",
    full_name: str = "Test Engineer",
    password: str = "StrongPass123!",
) -> dict:
    """Register a user (or login if already created) and return auth headers + user."""
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    if resp.status_code == 409:
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": password},
        )
    assert resp.status_code in (200, 201), resp.text
    data = resp.json()
    return {
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
        "token": data["access_token"],
        "user": data["user"],
    }
