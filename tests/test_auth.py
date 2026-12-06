"""Authentication, JWT, password hashing, and user isolation tests."""

from __future__ import annotations

from app.core.security import hash_password, verify_password
from app.models.user import User
from tests.conftest import register_and_login


def test_password_hashing_never_stores_plaintext():
    plain = "MySuperSecret99!"
    hashed = hash_password(plain)
    assert hashed != plain
    assert hashed.startswith("$2")
    assert verify_password(plain, hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_register_login_and_current_user(client, db_session):
    reg_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Engineer",
            "password": "StrongPassword123!",
        },
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == "alice@example.com"
    assert "hashed_password" not in reg_data["user"]
    assert "password" not in reg_data["user"]

    # Confirm DB stores hash, not plaintext
    user_row = db_session.query(User).filter(User.email == "alice@example.com").first()
    assert user_row is not None
    assert user_row.hashed_password != "StrongPassword123!"

    # Duplicate registration rejected
    dup_resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@example.com",
            "full_name": "Alice Duplicate",
            "password": "StrongPassword123!",
        },
    )
    assert dup_resp.status_code == 409

    # Login succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # Incorrect password fails
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "Incorrect!"},
    )
    assert bad_login.status_code == 401

    # Protected /me succeeds with token
    me_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@example.com"


def test_unauthorized_requests_blocked(client):
    for endpoint in ("/api/v1/auth/me", "/api/v1/uploads", "/api/v1/logs", "/api/v1/incidents", "/api/v1/analytics/overview"):
        resp = client.get(endpoint)
        assert resp.status_code == 401


def test_user_data_isolation(client):
    user_a = register_and_login(client, email="user_a@example.com", full_name="User A")
    user_b = register_and_login(client, email="user_b@example.com", full_name="User B")

    sample_log = b"2026-11-26 10:00:00 ERROR db: Database connection refused\n"
    up_resp = client.post(
        "/api/v1/uploads",
        headers=user_a["headers"],
        files={"file": ("a.log", sample_log, "text/plain")},
    )
    assert up_resp.status_code == 201
    file_id = up_resp.json()["file"]["id"]

    # User B cannot see or delete User A's file or logs
    assert client.get("/api/v1/uploads", headers=user_b["headers"]).json()["total"] == 0
    assert client.get(f"/api/v1/uploads/{file_id}", headers=user_b["headers"]).status_code == 404
    assert client.delete(f"/api/v1/uploads/{file_id}", headers=user_b["headers"]).status_code == 404
    assert client.get("/api/v1/logs", headers=user_b["headers"]).json()["total"] == 0
