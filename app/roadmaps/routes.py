"""Roadmap CRUD, generation, refinement and completion endpoints.

All routes here are protected by `@jwt_required` and scoped to the
authenticated user.
"""
from __future__ import annotations

from flask import Blueprint, g, jsonify, request
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from ..auth.jwt_utils import jwt_required
from ..extensions import db
from ..models import (
    Roadmap,
    RoadmapLevel,
    RoadmapTopic,
    TopicCompletion,
)
from .llm_client import LLMError, chat_refine, generate_roadmap

roadmaps_bp = Blueprint("roadmaps", __name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _user_id() -> int:
    return g.current_user.id


def _get_owned_roadmap(roadmap_id: int) -> Roadmap | None:
    return Roadmap.query.filter_by(id=roadmap_id, user_id=_user_id()).first()


def _serialize_roadmap_with_topics(roadmap: Roadmap) -> dict:
    topics = roadmap.topics
    completed_ids = {
        c.roadmap_topic_id
        for c in TopicCompletion.query.filter_by(user_id=_user_id()).all()
    }

    by_level: dict[str, list[dict]] = {lvl: [] for lvl in RoadmapLevel.values()}
    total = 0
    completed = 0
    for t in topics:
        item = {
            "id": t.id,
            "level": t.level,
            "title": t.title,
            "description": t.description,
            "order_index": t.order_index,
            "completed": t.id in completed_ids,
        }
        by_level.setdefault(t.level, []).append(item)
        total += 1
        if item["completed"]:
            completed += 1

    progress = {
        "total": total,
        "completed": completed,
        "percent": round((completed / total) * 100, 1) if total else 0.0,
    }
    progress_by_level = {}
    for level, items in by_level.items():
        c = sum(1 for i in items if i["completed"])
        progress_by_level[level] = {
            "total": len(items),
            "completed": c,
            "percent": round((c / len(items)) * 100, 1) if items else 0.0,
        }

    return {
        "id": roadmap.id,
        "topic_name": roadmap.topic_name,
        "created_at": roadmap.created_at.isoformat() if roadmap.created_at else None,
        "levels": by_level,
        "progress": progress,
        "progress_by_level": progress_by_level,
    }


def _persist_generated_roadmap(user_id: int, topic_name: str, payload: dict) -> Roadmap:
    """Translate model output into Roadmap + RoadmapTopic rows."""
    roadmap = Roadmap(user_id=user_id, topic_name=topic_name)
    db.session.add(roadmap)
    db.session.flush()

    for level, items in payload["levels"].items():
        for index, item in enumerate(items):
            db.session.add(
                RoadmapTopic(
                    roadmap_id=roadmap.id,
                    level=level,
                    title=item["title"],
                    description=item.get("description", ""),
                    order_index=index,
                )
            )
    return roadmap


# ---------------------------------------------------------------------------
# Roadmap inventory + generation
# ---------------------------------------------------------------------------

@roadmaps_bp.route("", methods=["GET"])
@jwt_required
def list_roadmaps():
    """Dashboard view: all roadmaps for the user with progress per level."""
    user_id = _user_id()
    roadmaps = (
        Roadmap.query.filter_by(user_id=user_id)
        .order_by(Roadmap.created_at.desc())
        .all()
    )

    # Pre-aggregate completions in one query.
    completions = {
        c.roadmap_topic_id
        for c in TopicCompletion.query.filter_by(user_id=user_id).all()
    }

    out = []
    for r in roadmaps:
        total = len(r.topics)
        completed = sum(1 for t in r.topics if t.id in completions)
        out.append(
            {
                "id": r.id,
                "topic_name": r.topic_name,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "topic_count": total,
                "completed_count": completed,
                "percent": round((completed / total) * 100, 1) if total else 0.0,
            }
        )
    return jsonify({"roadmaps": out})


@roadmaps_bp.route("", methods=["POST"])
@jwt_required
def create_roadmap():
    """Generate a roadmap and persist it."""
    data = request.get_json(silent=True) or {}
    topic_name = (data.get("topic") or data.get("topic_name") or "").strip()
    if not topic_name:
        return jsonify({"error": "`topic` is required."}), 400
    if len(topic_name) > 255:
        return jsonify({"error": "Topic name is too long (max 255)."}), 400

    user_id = _user_id()

    # Cheap pre-check; the DB unique constraint is the source of truth.
    existing = Roadmap.query.filter(
        Roadmap.user_id == user_id,
        func.lower(Roadmap.topic_name) == topic_name.lower(),
    ).first()
    if existing is not None:
        return (
            jsonify(
                {
                    "error": "You already have a roadmap for this topic.",
                    "roadmap_id": existing.id,
                }
            ),
            409,
        )

    try:
        payload = generate_roadmap(topic_name)
    except LLMError as exc:
        return jsonify({"error": str(exc)}), 502

    roadmap = _persist_generated_roadmap(user_id, topic_name, payload)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return (
            jsonify({"error": "You already have a roadmap for this topic."}),
            409,
        )

    return jsonify({"roadmap": _serialize_roadmap_with_topics(roadmap)}), 201


@roadmaps_bp.route("/<int:roadmap_id>", methods=["GET"])
@jwt_required
def get_roadmap(roadmap_id: int):
    roadmap = _get_owned_roadmap(roadmap_id)
    if roadmap is None:
        return jsonify({"error": "roadmap not found"}), 404
    return jsonify({"roadmap": _serialize_roadmap_with_topics(roadmap)})


@roadmaps_bp.route("/<int:roadmap_id>", methods=["DELETE"])
@jwt_required
def delete_roadmap(roadmap_id: int):
    roadmap = _get_owned_roadmap(roadmap_id)
    if roadmap is None:
        return jsonify({"error": "roadmap not found"}), 404
    db.session.delete(roadmap)
    db.session.commit()
    return jsonify({"deleted": True})


# ---------------------------------------------------------------------------
# Topic completion
# ---------------------------------------------------------------------------

@roadmaps_bp.route("/topics/<int:topic_id>/complete", methods=["POST"])
@jwt_required
def toggle_completion(topic_id: int):
    """Toggle (or explicitly set via JSON `completed`) a topic's completion."""
    user_id = _user_id()
    topic = (
        db.session.query(RoadmapTopic)
        .join(Roadmap, Roadmap.id == RoadmapTopic.roadmap_id)
        .filter(RoadmapTopic.id == topic_id, Roadmap.user_id == user_id)
        .first()
    )
    if topic is None:
        return jsonify({"error": "topic not found"}), 404

    body = request.get_json(silent=True) or {}
    explicit = body.get("completed")

    existing = TopicCompletion.query.filter_by(
        user_id=user_id, roadmap_topic_id=topic.id
    ).first()

    if explicit is True or (explicit is None and existing is None):
        if existing is None:
            db.session.add(
                TopicCompletion(user_id=user_id, roadmap_topic_id=topic.id)
            )
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
        completed = True
    else:
        if existing is not None:
            db.session.delete(existing)
            db.session.commit()
        completed = False

    return jsonify({"topic_id": topic.id, "completed": completed})


# ---------------------------------------------------------------------------
# All Topics flat view
# ---------------------------------------------------------------------------

@roadmaps_bp.route("/topics/all", methods=["GET"])
@jwt_required
def list_all_topics():
    """Flat list of every topic across all roadmaps for the user."""
    user_id = _user_id()
    rows = (
        db.session.query(RoadmapTopic, Roadmap)
        .join(Roadmap, Roadmap.id == RoadmapTopic.roadmap_id)
        .filter(Roadmap.user_id == user_id)
        .order_by(Roadmap.topic_name, RoadmapTopic.level, RoadmapTopic.order_index)
        .all()
    )
    completions = {
        c.roadmap_topic_id
        for c in TopicCompletion.query.filter_by(user_id=user_id).all()
    }
    out = []
    for topic, roadmap in rows:
        out.append(
            {
                "id": topic.id,
                "title": topic.title,
                "description": topic.description,
                "level": topic.level,
                "order_index": topic.order_index,
                "completed": topic.id in completions,
                "roadmap_id": roadmap.id,
                "roadmap_topic_name": roadmap.topic_name,
            }
        )
    return jsonify({"topics": out})


# ---------------------------------------------------------------------------
# Chatbot refinement (add / remove a single topic)
# ---------------------------------------------------------------------------

@roadmaps_bp.route("/<int:roadmap_id>/chat", methods=["POST"])
@jwt_required
def chat(roadmap_id: int):
    roadmap = _get_owned_roadmap(roadmap_id)
    if roadmap is None:
        return jsonify({"error": "roadmap not found"}), 404

    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    if not message:
        return jsonify({"error": "`message` is required."}), 400

    current = [
        {
            "id": t.id,
            "level": t.level,
            "title": t.title,
            "order_index": t.order_index,
        }
        for t in roadmap.topics
    ]

    try:
        result = chat_refine(roadmap.topic_name, current, message)
    except LLMError as exc:
        return jsonify({"error": str(exc)}), 502

    applied = _apply_chat_action(roadmap, result)
    db.session.commit()

    return jsonify(
        {
            "reply": result.get("reply", ""),
            "action": result.get("action"),
            "applied": applied,
            "roadmap": _serialize_roadmap_with_topics(roadmap),
        }
    )


def _apply_chat_action(roadmap: Roadmap, action: dict) -> dict:
    """Mutate the roadmap based on the model's structured action."""
    kind = action.get("action")
    if kind == "add":
        level = action["level"]
        siblings = sorted(
            [t for t in roadmap.topics if t.level == level],
            key=lambda t: t.order_index,
        )
        after_id = action.get("after_topic_id")
        insert_at = len(siblings)
        if after_id is not None:
            for i, t in enumerate(siblings):
                if t.id == after_id:
                    insert_at = i + 1
                    break

        # Shift subsequent siblings down to make room.
        for t in siblings[insert_at:]:
            t.order_index += 1

        new_topic = RoadmapTopic(
            roadmap_id=roadmap.id,
            level=level,
            title=action["title"],
            description=action.get("description", ""),
            order_index=insert_at,
        )
        db.session.add(new_topic)
        db.session.flush()
        return {
            "added_topic": {
                "id": new_topic.id,
                "level": new_topic.level,
                "title": new_topic.title,
                "description": new_topic.description,
                "order_index": new_topic.order_index,
            }
        }

    if kind == "remove":
        topic_id = action["topic_id"]
        topic = next((t for t in roadmap.topics if t.id == topic_id), None)
        if topic is None:
            return {"error": "topic not found in this roadmap"}
        removed_level = topic.level
        removed_index = topic.order_index
        db.session.delete(topic)
        db.session.flush()
        for t in roadmap.topics:
            if t.level == removed_level and t.order_index > removed_index:
                t.order_index -= 1
        return {"removed_topic_id": topic_id}

    return {"noop": True}
