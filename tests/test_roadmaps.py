"""Roadmap endpoint tests with the LLM client mocked."""
from unittest.mock import patch


LLM_PAYLOAD = {
    "topic": "Kubernetes",
    "levels": {
        "beginner": [
            {"title": "Containers 101", "description": "What containers are."},
            {"title": "kubectl basics", "description": "Talking to a cluster."},
        ],
        "intermediate": [
            {"title": "Deployments", "description": "Rolling updates."},
        ],
        "master": [
            {"title": "Operators", "description": "CRDs and controllers."},
        ],
    },
}


def _create_roadmap(client, headers, topic="Kubernetes", payload=None):
    payload = payload or LLM_PAYLOAD
    with patch("app.roadmaps.routes.generate_roadmap", return_value=payload):
        return client.post(
            "/api/roadmaps", json={"topic": topic}, headers=headers
        )


def test_create_roadmap_persists_levels(client, auth_headers):
    res = _create_roadmap(client, auth_headers)
    assert res.status_code == 201, res.get_json()
    body = res.get_json()["roadmap"]
    assert body["topic_name"] == "Kubernetes"
    assert len(body["levels"]["beginner"]) == 2
    assert len(body["levels"]["intermediate"]) == 1
    assert len(body["levels"]["master"]) == 1
    assert body["progress"]["total"] == 4
    assert body["progress"]["completed"] == 0


def test_cannot_create_two_roadmaps_for_same_topic(client, auth_headers):
    assert _create_roadmap(client, auth_headers).status_code == 201
    res = _create_roadmap(client, auth_headers)
    assert res.status_code == 409


def test_list_roadmaps(client, auth_headers):
    _create_roadmap(client, auth_headers, topic="Rust")
    _create_roadmap(client, auth_headers, topic="Go")
    res = client.get("/api/roadmaps", headers=auth_headers)
    assert res.status_code == 200
    names = sorted(r["topic_name"] for r in res.get_json()["roadmaps"])
    assert names == ["Go", "Rust"]


def test_get_roadmap_isolated_per_user(client, auth_headers):
    res = _create_roadmap(client, auth_headers)
    rid = res.get_json()["roadmap"]["id"]

    other = client.post(
        "/api/auth/register",
        json={
            "username": "intruder",
            "email": "intruder@example.com",
            "password": "hunter22",
        },
    )
    other_token = other.get_json()["token"]
    forbidden = client.get(
        f"/api/roadmaps/{rid}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert forbidden.status_code == 404


def test_toggle_completion(client, auth_headers):
    res = _create_roadmap(client, auth_headers)
    topic = res.get_json()["roadmap"]["levels"]["beginner"][0]
    tid = topic["id"]

    on = client.post(
        f"/api/roadmaps/topics/{tid}/complete", headers=auth_headers
    )
    assert on.status_code == 200
    assert on.get_json() == {"topic_id": tid, "completed": True}

    off = client.post(
        f"/api/roadmaps/topics/{tid}/complete", headers=auth_headers
    )
    assert off.get_json()["completed"] is False


def test_all_topics_flat_view(client, auth_headers):
    _create_roadmap(client, auth_headers)
    res = client.get("/api/roadmaps/topics/all", headers=auth_headers)
    assert res.status_code == 200
    topics = res.get_json()["topics"]
    assert len(topics) == 4
    levels = {t["level"] for t in topics}
    assert levels == {"beginner", "intermediate", "master"}


def test_chatbot_can_add_topic(client, auth_headers):
    create = _create_roadmap(client, auth_headers)
    rid = create.get_json()["roadmap"]["id"]

    add_action = {
        "action": "add",
        "level": "intermediate",
        "title": "Helm Charts",
        "description": "Package manager.",
        "after_topic_id": None,
        "reply": "Added Helm Charts.",
    }
    with patch(
        "app.roadmaps.routes.chat_refine", return_value=add_action
    ):
        res = client.post(
            f"/api/roadmaps/{rid}/chat",
            json={"message": "Add Helm Charts to intermediate"},
            headers=auth_headers,
        )
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "add"
    titles = [t["title"] for t in body["roadmap"]["levels"]["intermediate"]]
    assert "Helm Charts" in titles


def test_chatbot_can_remove_topic(client, auth_headers):
    create = _create_roadmap(client, auth_headers)
    roadmap = create.get_json()["roadmap"]
    rid = roadmap["id"]
    target = roadmap["levels"]["beginner"][0]

    remove_action = {
        "action": "remove",
        "topic_id": target["id"],
        "reply": "Removed.",
    }
    with patch(
        "app.roadmaps.routes.chat_refine", return_value=remove_action
    ):
        res = client.post(
            f"/api/roadmaps/{rid}/chat",
            json={"message": "Remove " + target["title"]},
            headers=auth_headers,
        )
    assert res.status_code == 200
    remaining = [
        t["title"] for t in res.get_json()["roadmap"]["levels"]["beginner"]
    ]
    assert target["title"] not in remaining
