"""Application configuration loaded from environment variables."""
import os
from datetime import timedelta


class Config:
    """Base configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
    JWT_SECRET_KEY = os.environ.get(
        "JWT_SECRET_KEY", os.environ.get("SECRET_KEY", "dev-jwt-secret-change-me")
    )
    JWT_EXPIRATION = timedelta(
        hours=int(os.environ.get("JWT_EXPIRATION_HOURS", "24"))
    )

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "postgresql://pathforge:pathforge@db:5432/pathforge",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")


class TestConfig(Config):
    """Configuration used for the pytest suite."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "TEST_DATABASE_URL", "sqlite:///:memory:"
    )
    JWT_SECRET_KEY = "test-jwt-secret"
    GROQ_API_KEY = "test-groq-key"
