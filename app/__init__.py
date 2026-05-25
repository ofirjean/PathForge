"""Flask application factory for PathForge."""
import os

from flask import Flask, jsonify, render_template

from .config import Config
from .extensions import db, migrate, cors


def create_app(config_object: type | None = None) -> Flask:
    """Create and configure a Flask application instance."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(config_object or Config)

    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": "*"}},
        supports_credentials=True,
    )

    # Import models so SQLAlchemy registers them on the metadata.
    from . import models  # noqa: F401

    from .auth.routes import auth_bp
    from .roadmaps.routes import roadmaps_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(roadmaps_bp, url_prefix="/api/roadmaps")

    register_frontend_routes(app)
    register_error_handlers(app)

    # Auto-create tables in non-production / test environments where Alembic
    # migrations may not have been run yet. Safe and idempotent, and tolerant
    # of concurrent worker startup races (two workers may both reach
    # CREATE TABLE before either commits).
    if app.config.get("TESTING") or os.environ.get("AUTO_CREATE_TABLES") == "1":
        from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

        with app.app_context():
            try:
                db.create_all()
            except (IntegrityError, ProgrammingError, OperationalError) as exc:
                # Another worker won the race; tables already exist.
                app.logger.warning("db.create_all() race ignored: %s", exc)
                db.session.rollback()

    return app


def register_frontend_routes(app: Flask) -> None:
    """Serve the static HTML pages."""

    @app.route("/")
    def index():
        return render_template("login.html")

    @app.route("/register")
    def register_page():
        return render_template("register.html")

    @app.route("/dashboard")
    def dashboard_page():
        return render_template("dashboard.html")

    @app.route("/roadmap/<int:roadmap_id>")
    def roadmap_page(roadmap_id: int):
        return render_template("roadmap.html", roadmap_id=roadmap_id)

    @app.route("/topics")
    def all_topics_page():
        return render_template("all_topics.html")

    @app.route("/health")
    def health():
        return jsonify({"status": "ok"})


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(404)
    def not_found(_err):
        return jsonify({"error": "not found"}), 404

    @app.errorhandler(500)
    def server_error(err):
        app.logger.exception(err)
        return jsonify({"error": "internal server error"}), 500
