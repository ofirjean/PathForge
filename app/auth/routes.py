"""Authentication endpoints: register, login, current-user."""
import re

from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import User
from .jwt_utils import encode_token, jwt_required

auth_bp = Blueprint("auth", __name__)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,64}$")


def _bad_request(msg: str, status: int = 400):
    return jsonify({"error": msg}), status


@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not USERNAME_RE.match(username):
        return _bad_request(
            "Username must be 3-64 characters (letters, digits, _ . -)."
        )
    if not EMAIL_RE.match(email):
        return _bad_request("A valid email address is required.")
    if len(password) < 6:
        return _bad_request("Password must be at least 6 characters long.")

    user = User(username=username, email=email)
    try:
        user.set_password(password)
    except ValueError as exc:
        return _bad_request(str(exc))

    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return _bad_request("Username or email already taken.", status=409)

    token = encode_token(user.id)
    return (
        jsonify({"user": user.to_dict(), "token": token}),
        201,
    )


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    identifier = (data.get("username") or data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not identifier or not password:
        return _bad_request("username/email and password are required.")

    user = User.query.filter(
        (db.func.lower(User.username) == identifier)
        | (db.func.lower(User.email) == identifier)
    ).first()

    if user is None or not user.check_password(password):
        return _bad_request("Invalid credentials.", status=401)

    token = encode_token(user.id)
    return jsonify({"user": user.to_dict(), "token": token})


@auth_bp.route("/me", methods=["GET"])
@jwt_required
def me():
    return jsonify({"user": g.current_user.to_dict()})
