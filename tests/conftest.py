"""Shared pytest fixtures."""
import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db as _db


@pytest.fixture()
def app():
    """A fresh Flask app + in-memory SQLite database for every test."""
    application = create_app(TestConfig)
    with application.app_context():
        _db.create_all()
        yield application
        _db.session.remove()
        _db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def db(app):
    return _db


@pytest.fixture()
def auth_headers(client):
    """Register a user and return Authorization headers for them."""
    res = client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "email": "alice@example.com",
            "password": "supersecret",
        },
    )
    assert res.status_code == 201, res.get_json()
    token = res.get_json()["token"]
    return {"Authorization": f"Bearer {token}"}
