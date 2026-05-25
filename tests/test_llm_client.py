"""Unit tests for the LLM response normalizer / parser."""
import pytest

from app.roadmaps import llm_client


def test_strip_code_fence_json_block():
    raw = "```json\n{\"a\": 1}\n```"
    assert llm_client._strip_code_fence(raw) == '{"a": 1}'


def test_parse_json_extracts_embedded_object():
    raw = "Sure! Here you go:\n{\"x\": 2}\nThanks."
    assert llm_client._parse_json(raw) == {"x": 2}


def test_parse_json_raises_on_garbage():
    with pytest.raises(llm_client.LLMError):
        llm_client._parse_json("totally not json")


def test_normalize_roadmap_happy_path():
    data = {
        "topic": "Rust",
        "levels": {
            "beginner": [{"title": "Vars", "description": "let mut"}],
            "intermediate": [{"title": "Traits", "description": "polymorphism"}],
            "master": [{"title": "Async", "description": "futures"}],
        },
    }
    out = llm_client._normalize_roadmap(data, "Rust")
    assert out["topic"] == "Rust"
    assert out["levels"]["beginner"][0]["title"] == "Vars"


def test_normalize_roadmap_rejects_missing_level():
    data = {"levels": {"beginner": [{"title": "X", "description": ""}]}}
    with pytest.raises(llm_client.LLMError):
        llm_client._normalize_roadmap(data, "Rust")


def test_normalize_chat_add():
    out = llm_client._normalize_chat(
        {
            "action": "add",
            "level": "beginner",
            "title": "New",
            "description": "...",
            "after_topic_id": 5,
            "reply": "ok",
        }
    )
    assert out["action"] == "add"
    assert out["after_topic_id"] == 5


def test_normalize_chat_remove_requires_int_id():
    with pytest.raises(llm_client.LLMError):
        llm_client._normalize_chat({"action": "remove", "topic_id": "abc"})


def test_normalize_chat_falls_back_to_noop():
    out = llm_client._normalize_chat({"action": "regenerate", "reply": "no"})
    assert out["action"] == "noop"
