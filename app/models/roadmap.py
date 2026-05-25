"""Roadmap, topic and completion models."""
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import UniqueConstraint, Index

from ..extensions import db


class RoadmapLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    MASTER = "master"

    @classmethod
    def values(cls) -> list[str]:
        return [m.value for m in cls]


class Roadmap(db.Model):
    __tablename__ = "roadmaps"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic_name = db.Column(db.String(255), nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    topics = db.relationship(
        "RoadmapTopic",
        backref="roadmap",
        lazy="select",
        cascade="all, delete-orphan",
        order_by="RoadmapTopic.level, RoadmapTopic.order_index",
    )

    __table_args__ = (
        UniqueConstraint("user_id", "topic_name", name="uq_roadmap_user_topic"),
    )

    def topics_by_level(self, level: str) -> list["RoadmapTopic"]:
        return [t for t in self.topics if t.level == level]

    def to_dict(self, include_topics: bool = False) -> dict:
        data = {
            "id": self.id,
            "user_id": self.user_id,
            "topic_name": self.topic_name,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_topics:
            data["topics"] = [t.to_dict() for t in self.topics]
        return data


class RoadmapTopic(db.Model):
    __tablename__ = "roadmap_topics"

    id = db.Column(db.Integer, primary_key=True)
    roadmap_id = db.Column(
        db.Integer,
        db.ForeignKey("roadmaps.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level = db.Column(db.String(32), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    order_index = db.Column(db.Integer, nullable=False, default=0)

    completions = db.relationship(
        "TopicCompletion",
        backref="topic",
        lazy="select",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_roadmap_topics_roadmap_level", "roadmap_id", "level"),
    )

    def to_dict(self, user_id: int | None = None) -> dict:
        completed = False
        if user_id is not None:
            completed = any(c.user_id == user_id for c in self.completions)
        return {
            "id": self.id,
            "roadmap_id": self.roadmap_id,
            "level": self.level,
            "title": self.title,
            "description": self.description,
            "order_index": self.order_index,
            "completed": completed,
        }


class TopicCompletion(db.Model):
    __tablename__ = "topic_completions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    roadmap_topic_id = db.Column(
        db.Integer,
        db.ForeignKey("roadmap_topics.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    completed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    __table_args__ = (
        UniqueConstraint(
            "user_id", "roadmap_topic_id", name="uq_completion_user_topic"
        ),
    )
