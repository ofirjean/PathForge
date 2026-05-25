"""Tests for register / login / JWT middleware."""


def test_register_success(client):
    res = client.post(
        "/api/auth/register",
        json={
            "username": "bob",
            "email": "bob@example.com",
            "password": "hunter22",
        },
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["user"]["username"] == "bob"
    assert body["user"]["email"] == "bob@example.com"
    assert body["token"]


def test_register_duplicate_email_rejected(client):
    payload = {
        "username": "carol",
        "email": "carol@example.com",
        "password": "hunter22",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    payload["username"] = "carol2"
    res = client.post("/api/auth/register", json=payload)
    assert res.status_code == 409


def test_register_validates_email(client):
    res = client.post(
        "/api/auth/register",
        json={"username": "dave", "email": "not-an-email", "password": "hunter22"},
    )
    assert res.status_code == 400


def test_register_validates_password_length(client):
    res = client.post(
        "/api/auth/register",
        json={"username": "eve", "email": "eve@example.com", "password": "x"},
    )
    assert res.status_code == 400


def test_login_with_username_or_email(client):
    client.post(
        "/api/auth/register",
        json={
            "username": "frank",
            "email": "frank@example.com",
            "password": "hunter22",
        },
    )
    by_username = client.post(
        "/api/auth/login", json={"username": "frank", "password": "hunter22"}
    )
    assert by_username.status_code == 200
    assert by_username.get_json()["token"]

    by_email = client.post(
        "/api/auth/login",
        json={"email": "frank@example.com", "password": "hunter22"},
    )
    assert by_email.status_code == 200


def test_login_wrong_password_rejected(client):
    client.post(
        "/api/auth/register",
        json={
            "username": "gina",
            "email": "gina@example.com",
            "password": "hunter22",
        },
    )
    res = client.post(
        "/api/auth/login", json={"username": "gina", "password": "wrong"}
    )
    assert res.status_code == 401


def test_protected_route_requires_token(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401


def test_protected_route_with_token(client, auth_headers):
    res = client.get("/api/auth/me", headers=auth_headers)
    assert res.status_code == 200
    assert res.get_json()["user"]["username"] == "alice"


def test_protected_route_rejects_garbage_token(client):
    res = client.get(
        "/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"}
    )
    assert res.status_code == 401
