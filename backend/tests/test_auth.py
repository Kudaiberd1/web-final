from app.security import create_access_token


def test_register_success(client):
    res = client.post(
        "/api/auth/register",
        json={"email": "Alice@Example.com", "username": "alice", "password": "Secret123!"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["access_token"]
    assert body["user"]["email"] == "alice@example.com"
    assert "password" not in str(body)


def test_password_is_stored_as_argon2_hash(client, db):
    from app.models import User

    client.post("/api/auth/register", json={"email": "a@example.com", "username": "aa1", "password": "Secret123!"})
    user = db.query(User).one()
    assert user.password_hash.startswith("$argon2")
    assert "Secret123!" not in user.password_hash


def test_register_duplicate_email_rejected(client, register):
    register("alice")
    res = client.post(
        "/api/auth/register",
        json={"email": "ALICE@example.com", "username": "alice2", "password": "Secret123!"},
    )
    assert res.status_code == 409


def test_register_invalid_input_rejected(client):
    res = client.post("/api/auth/register", json={"email": "not-an-email", "username": "x", "password": "123"})
    assert res.status_code == 422


def test_login_success(client, register):
    register("alice")
    res = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Secret123!"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200 and me.json()["username"] == "alice"


def test_login_wrong_password_rejected(client, register):
    register("alice")
    res = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-pass"})
    assert res.status_code == 401


def test_protected_request_without_token_rejected(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/meetups", json={}).status_code == 401


def test_forged_token_rejected(client, register):
    register("alice")
    forged = "Bearer " + create_access_token(1)[:-4] + "abcd"
    assert client.get("/api/auth/me", headers={"Authorization": forged}).status_code == 401


def test_frontend_files_are_revalidated(client):
    res = client.get("/js/pages/meetup.js")
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-cache"
