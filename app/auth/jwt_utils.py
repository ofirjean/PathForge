"""JWT helpers and the `@jwt_required` decorator used as middleware."""
from datetime import datetime, timezone
from functools import wraps

import jwt
from flask import current_app, g, jsonify, request

from ..models import User


def encode_token(user_id: int) -> str:
    """Generate a signed JWT for the given user id."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": int(now.timestamp()),
        "exp": int((now + current_app.config["JWT_EXPIRATION"]).timestamp()),
    }
    token = jwt.encode(
        payload, current_app.config["JWT_SECRET_KEY"], algorithm="HS256"
    )
    if isinstance(token, bytes):  # PyJWT < 2 returns bytes
        token = token.decode("utf-8")
    return token


def decode_token(token: str) -> dict:
    """Decode a JWT, raising jwt exceptions on failure."""
    return jwt.decode(
        token, current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"]
    )


def _extract_token() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header.split(None, 1)[1].strip() or None
    # Fallback: allow ?token=... for convenience (e.g. links)
    return request.args.get("token")


def jwt_required(fn):
    """Decorator enforcing a valid JWT and attaching the user to `flask.g`."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        token = _extract_token()
        if not token:
            return jsonify({"error": "missing or malformed Authorization header"}), 401
        try:
            payload = decode_token(token)
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "invalid token"}), 401

        try:
            user_id = int(payload.get("sub"))
        except (TypeError, ValueError):
            return jsonify({"error": "invalid token subject"}), 401

        user = User.query.get(user_id)
        if user is None:
            return jsonify({"error": "user no longer exists"}), 401

        g.current_user = user
        return fn(*args, **kwargs)

    return wrapper
