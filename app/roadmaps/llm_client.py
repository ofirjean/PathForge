"""Wrapper around the Groq SDK.

Encapsulates all model interactions (roadmap generation + chatbot refinement)
so the HTTP layer never imports the SDK directly. This keeps tests clean:
they patch this module, not the third-party library.

User-visible error messages here are intentionally service-agnostic - they
surface to the browser as toast text and should not name the upstream
provider.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any

from flask import current_app

logger = logging.getLogger(__name__)


class LLMError(RuntimeError):
    """Raised when the upstream model fails to return a usable response."""


def _get_client():
    """Lazy-import the SDK so tests can run without it installed/configured."""
    from groq import Groq

    api_key = current_app.config.get("GROQ_API_KEY")
    if not api_key:
        raise LLMError("GROQ_API_KEY is not configured.")
    return Groq(api_key=api_key)


def _model_name() -> str:
    return current_app.config.get("GROQ_MODEL", "llama-3.3-70b-versatile")


def _strip_code_fence(text: str) -> str:
    """Remove ```json ... ``` wrappers the model sometimes adds."""
    text = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL)
    if fence:
        return fence.group(1).strip()
    return text


def _parse_json(text: str) -> Any:
    cleaned = _strip_code_fence(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Fallback: try to find the first {...} block.
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        raise LLMError(f"Roadmap response was not valid JSON: {exc}") from exc


ROADMAP_PROMPT = """You are an expert curriculum designer. Build a learning
roadmap for the topic: "{topic}".

Return ONLY a JSON object with this exact shape (no prose, no markdown fences):

{{
  "topic": "<the topic name>",
  "levels": {{
    "beginner":     [{{"title": "...", "description": "..."}}],
    "intermediate": [{{"title": "...", "description": "..."}}],
    "master":       [{{"title": "...", "description": "..."}}]
  }}
}}

Rules:
- Each level is an ordered list (the order is the recommended learning order).
- Each topic has a short (max ~25 words) `description`.
- Choose an appropriate number of topics per level based on complexity.
- `title` must be concise (max ~60 chars).
- Do not include any keys other than the ones above.
- Output strictly valid JSON.
"""


CHAT_PROMPT = """You are a roadmap-refinement assistant for a learning roadmap
on the topic: "{topic}".

Here is the CURRENT roadmap as JSON (with topic ids):
{current}

The user just said:
"{message}"

You can ONLY perform ONE of these actions per response:
- add a new topic to a specific level
- remove an existing topic by id

Return ONLY a JSON object (no prose, no markdown fences) using this schema:

For an add:
{{
  "action": "add",
  "level": "beginner" | "intermediate" | "master",
  "title": "<short title>",
  "description": "<short description>",
  "after_topic_id": <id or null>,   // insert after this topic; null = append
  "reply": "<short message to the user>"
}}

For a remove:
{{
  "action": "remove",
  "topic_id": <id>,
  "reply": "<short message to the user>"
}}

If the user's request cannot be fulfilled with a single add or remove,
respond with:
{{
  "action": "noop",
  "reply": "<short explanation>"
}}

Output strictly valid JSON only.
"""


def _chat_completion(prompt: str) -> str:
    """Run a single chat completion against Groq and return the text body."""
    client = _get_client()
    completion = client.chat.completions.create(
        model=_model_name(),
        messages=[{"role": "user", "content": prompt}],
        # The Groq API enforces strict JSON output when the prompt includes
        # the word "JSON" (both of our prompts do). This removes the need
        # to defensively strip markdown fences in the happy path - we keep
        # `_strip_code_fence` only as a safety net.
        response_format={"type": "json_object"},
        temperature=0.7,
    )
    choices = getattr(completion, "choices", None) or []
    if not choices:
        return ""
    message = getattr(choices[0], "message", None)
    return (getattr(message, "content", None) or "") if message else ""


def generate_roadmap(topic: str) -> dict:
    """Generate a 3-level roadmap for `topic`."""
    prompt = ROADMAP_PROMPT.format(topic=topic)
    try:
        text = _chat_completion(prompt)
    except LLMError:
        raise
    except Exception as exc:  # pragma: no cover - SDK errors vary
        logger.exception("Roadmap generation failed")
        raise LLMError(f"Roadmap generation failed: {exc}") from exc

    if not text:
        raise LLMError("Roadmap generation returned an empty response.")

    data = _parse_json(text)
    return _normalize_roadmap(data, topic)


def chat_refine(
    topic: str, current_roadmap: list[dict], user_message: str
) -> dict:
    """Propose a single add/remove against the current roadmap."""
    prompt = CHAT_PROMPT.format(
        topic=topic,
        current=json.dumps(current_roadmap, ensure_ascii=False),
        message=user_message,
    )
    try:
        text = _chat_completion(prompt)
    except LLMError:
        raise
    except Exception as exc:  # pragma: no cover
        logger.exception("Roadmap refinement failed")
        raise LLMError(f"Roadmap refinement failed: {exc}") from exc

    if not text:
        raise LLMError("Roadmap refinement returned an empty response.")

    return _normalize_chat(_parse_json(text))


def _normalize_roadmap(data: Any, topic: str) -> dict:
    """Coerce the model output into our canonical shape."""
    if not isinstance(data, dict):
        raise LLMError("Roadmap response was not a JSON object.")

    levels = data.get("levels") or {}
    if not isinstance(levels, dict):
        raise LLMError("Roadmap response is missing the `levels` object.")

    out_levels: dict[str, list[dict]] = {}
    for level in ("beginner", "intermediate", "master"):
        items = levels.get(level) or []
        if not isinstance(items, list):
            raise LLMError(f"Level `{level}` must be a list.")
        normalized: list[dict] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = (item.get("title") or "").strip()
            description = (item.get("description") or "").strip()
            if not title:
                continue
            normalized.append({"title": title[:255], "description": description})
        if not normalized:
            raise LLMError(f"Roadmap response had no topics for level `{level}`.")
        out_levels[level] = normalized

    return {
        "topic": (data.get("topic") or topic).strip() or topic,
        "levels": out_levels,
    }


def _normalize_chat(data: Any) -> dict:
    if not isinstance(data, dict):
        raise LLMError("Refinement response was not a JSON object.")

    action = (data.get("action") or "").strip().lower()
    reply = (data.get("reply") or "").strip()

    if action == "add":
        level = (data.get("level") or "").strip().lower()
        title = (data.get("title") or "").strip()
        description = (data.get("description") or "").strip()
        if level not in ("beginner", "intermediate", "master"):
            raise LLMError("Add action has invalid level.")
        if not title:
            raise LLMError("Add action is missing a title.")
        after = data.get("after_topic_id")
        try:
            after_id = int(after) if after is not None else None
        except (TypeError, ValueError):
            after_id = None
        return {
            "action": "add",
            "level": level,
            "title": title[:255],
            "description": description,
            "after_topic_id": after_id,
            "reply": reply or f"Added '{title}' to {level}.",
        }

    if action == "remove":
        try:
            topic_id = int(data.get("topic_id"))
        except (TypeError, ValueError) as exc:
            raise LLMError("Remove action requires an integer topic_id.") from exc
        return {
            "action": "remove",
            "topic_id": topic_id,
            "reply": reply or "Topic removed.",
        }

    return {
        "action": "noop",
        "reply": reply or "I can only add or remove a single topic at a time.",
    }
