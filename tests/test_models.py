"""Database model tests focused on the unique constraints."""
import pytest
from sqlalchemy.exc import IntegrityError

from app.models import (
    Roadmap,
    RoadmapTopic,
    TopicCompletion,
    User,
)


def _make_user(db, username="zoe", email="zoe@example.com"):
    u = User(username=username, email=email)
    u.set_password("hunter22")
    db.session.add(u)
    db.session.commit()
    return u


def test_password_hashing_round_trip(app, db):
    u = _make_user(db)
    assert u.password_hash != "hunter22"
    assert u.check_password("hunter22") is True
    assert u.check_password("wrong") is False


def test_roadmap_unique_constraint_on_user_topic(app, db):
    user = _make_user(db)
    db.session.add(Roadmap(user_id=user.id, topic_name="Kubernetes"))
    db.session.commit()

    db.session.add(Roadmap(user_id=user.id, topic_name="Kubernetes"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_two_users_can_share_topic_name(app, db):
    u1 = _make_user(db, username="u1", email="u1@example.com")
    u2 = _make_user(db, username="u2", email="u2@example.com")
    db.session.add(Roadmap(user_id=u1.id, topic_name="Kubernetes"))
    db.session.add(Roadmap(user_id=u2.id, topic_name="Kubernetes"))
    db.session.commit()
    assert Roadmap.query.count() == 2


def test_completion_uniqueness(app, db):
    user = _make_user(db)
    rm = Roadmap(user_id=user.id, topic_name="Rust")
    db.session.add(rm)
    db.session.flush()
    topic = RoadmapTopic(
        roadmap_id=rm.id, level="beginner", title="Ownership", order_index=0
    )
    db.session.add(topic)
    db.session.commit()

    db.session.add(TopicCompletion(user_id=user.id, roadmap_topic_id=topic.id))
    db.session.commit()

    db.session.add(TopicCompletion(user_id=user.id, roadmap_topic_id=topic.id))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_cascade_delete_roadmap_removes_topics(app, db):
    user = _make_user(db)
    rm = Roadmap(user_id=user.id, topic_name="Go")
    db.session.add(rm)
    db.session.flush()
    db.session.add(
        RoadmapTopic(
            roadmap_id=rm.id, level="beginner", title="Goroutines", order_index=0
        )
    )
    db.session.commit()

    assert RoadmapTopic.query.count() == 1
    db.session.delete(rm)
    db.session.commit()
    assert RoadmapTopic.query.count() == 0
