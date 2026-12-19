"""Model access. Agents call `LLM.complete_json`; nothing here can act on the world.

The wrapper has no tools: a model call returns JSON text and nothing else, so no agent
can approve, edit a record or send a message (OWASP excessive agency).
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Protocol

import anthropic

DEFAULT_MODEL = "claude-opus-5-5"


class LLMRefusal(RuntimeError):
    """The model declined the request (stop_reason == 'refusal')."""


class LLMTruncated(RuntimeError):
    """The response hit max_tokens before the JSON finished."""


class LLM(Protocol):
    model: str
    calls: list[dict]

    def complete_json(self, *, agent: str, prompt_version: str, system: str,
                      user: str, schema: dict) -> dict: ...


class AnthropicLLM:
    """Claude via the official SDK. Credentials come from the environment
    (ANTHROPIC_API_KEY, or an `ant auth login` profile). Keys live in a git-ignored .env."""

    def __init__(self, model: str | None = None, effort: str | None = None,
                 refusal_fallback: bool | None = None, max_tokens: int = 16000):
        self.model = model or os.environ.get("READINESS_MODEL", DEFAULT_MODEL)
        self.effort = effort or os.environ.get("READINESS_EFFORT", "medium")
        if refusal_fallback is None:
            refusal_fallback = os.environ.get("READINESS_REFUSAL_FALLBACK", "1") != "0"
        self.refusal_fallback = refusal_fallback
        self.max_tokens = max_tokens
        self.client = anthropic.Anthropic()
        self.calls: list[dict] = []

    def complete_json(self, *, agent: str, prompt_version: str, system: str,
                      user: str, schema: dict) -> dict:
        kwargs: dict[str, Any] = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": self.effort,
                           "format": {"type": "json_schema", "schema": schema}},
        )
        if self.refusal_fallback:
            resp = self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
        else:
            resp = self.client.messages.create(**kwargs)

        if resp.stop_reason == "refusal":
            raise LLMRefusal(f"{agent}: refused ({getattr(resp, 'stop_details', None)})")
        if resp.stop_reason == "max_tokens":
            raise LLMTruncated(f"{agent}: hit max_tokens")

        text = next(b.text for b in resp.content if b.type == "text")
        data = json.loads(text)
        self.calls.append({
            "agent": agent,
            "prompt_version": prompt_version,
            "model": getattr(resp, "model", self.model),
            "prompt_sha256": hashlib.sha256((system + user).encode("utf-8")).hexdigest(),
            "input_tokens": resp.usage.input_tokens,
            "output_tokens": resp.usage.output_tokens,
            "request_id": getattr(resp, "_request_id", None),
        })
        return data
