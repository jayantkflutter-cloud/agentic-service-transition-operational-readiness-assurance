"""Model access. Agents call `LLM.complete_json`; nothing here can act on the world.

The wrapper has no tools: a model call returns JSON text and nothing else, so no agent
can approve, edit a record or send a message (OWASP excessive agency).
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Protocol

import anthropic

DEFAULT_MODEL = "claude-opus-5-5"


class LLMRefusal(RuntimeError):
    """The model declined the request (stop_reason == 'refusal')."""


class LLMTruncated(RuntimeError):
    """The response hit max_tokens before the JSON finished."""


class LLMError(RuntimeError):
    """The backend failed (rate limit, usage limit, bad output). No partial result is used."""


class LLM(Protocol):
    model: str
    backend: str
    calls: list[dict]

    def complete_json(self, *, agent: str, prompt_version: str, system: str,
                      user: str, schema: dict) -> dict: ...


class AnthropicLLM:
    """Claude via the official SDK. Credentials come from the environment
    (ANTHROPIC_API_KEY, or an `ant auth login` profile). Keys live in a git-ignored .env."""

    backend = "anthropic-api"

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


class ClaudeCodeLLM:
    """Claude through the local Claude Code CLI (`claude -p`), so calls draw on the user's
    Claude subscription instead of a pay-per-token API key.

    Isolation: no tools (`--tools ""`), no MCP servers, no slash commands or skills, no saved
    session, our own system prompt, and a neutral working folder so no CLAUDE.md or project
    memory is loaded. Recommend-only still holds: the model can return JSON and nothing else.

    Caveats: the model is whatever Claude Code is set to use (see `model`, filled in after
    the first call) unless READINESS_CC_MODEL is set; subscription usage limits can interrupt a
    long run, so every response is cached on disk and a re-run resumes without repeating calls.
    """

    backend = "claude-code (subscription)"

    def __init__(self, model: str | None = None, effort: str | None = None,
                 cache_dir: str | Path | None = "runs/cache", timeout: int = 900):
        self.requested_model = model or os.environ.get("READINESS_CC_MODEL")
        self.model = self.requested_model or "claude-code default"
        self.effort = effort or os.environ.get("READINESS_EFFORT", "medium")
        self.timeout = timeout
        self.bin = shutil.which("claude")
        if not self.bin:
            raise LLMError("the `claude` command was not found on PATH; install Claude Code or use the API backend")
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cwd = tempfile.mkdtemp(prefix="readiness-cc-")  # neutral: no CLAUDE.md, no memory
        self.calls: list[dict] = []
        self.models_seen: set[str] = set()

    def _key(self, system: str, user: str, schema: dict) -> str:
        body = json.dumps([system, user, schema, self.requested_model, self.effort], sort_keys=True)
        return hashlib.sha256(body.encode("utf-8")).hexdigest()

    def complete_json(self, *, agent: str, prompt_version: str, system: str,
                      user: str, schema: dict) -> dict:
        key = self._key(system, user, schema)
        cached = self.cache_dir / f"{key}.json" if self.cache_dir else None
        if cached and cached.is_file():
            rec = json.loads(cached.read_text(encoding="utf-8"))
            self.models_seen.add(rec["model"])
            self.model = rec["model"]
            self.calls.append({"agent": agent, "prompt_version": prompt_version, "model": rec["model"],
                               "prompt_sha256": key, "backend": self.backend, "cached": True,
                               "input_tokens": rec.get("input_tokens"), "output_tokens": rec.get("output_tokens")})
            return rec["data"]

        sys_file = Path(self._cwd) / "system.txt"
        sys_file.write_text(system, encoding="utf-8")
        cmd = [self.bin, "-p", "--output-format", "json", "--no-session-persistence", "--tools", "",
               "--strict-mcp-config", "--disable-slash-commands", "--setting-sources", "",
               "--system-prompt-file", str(sys_file), "--json-schema", json.dumps(schema),
               "--effort", self.effort]
        if self.requested_model:
            cmd += ["--model", self.requested_model]
        try:
            proc = subprocess.run(cmd, input=user, capture_output=True, text=True, encoding="utf-8",
                                  cwd=self._cwd, timeout=self.timeout)
        except subprocess.TimeoutExpired as e:
            raise LLMError(f"{agent}: claude timed out after {self.timeout}s") from e
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError as e:
            raise LLMError(f"{agent}: claude returned no JSON (exit {proc.returncode}): "
                           f"{(proc.stderr or proc.stdout)[:300]!r}") from e
        if out.get("stop_reason") == "refusal":
            raise LLMRefusal(f"{agent}: refused")
        if out.get("is_error") or out.get("structured_output") is None:
            raise LLMError(f"{agent}: claude reported an error: {str(out.get('result'))[:300]!r} "
                           f"(status {out.get('api_error_status')}). A usage limit? Re-run later; "
                           "completed calls are cached.")
        data = out["structured_output"]
        used = list((out.get("modelUsage") or {}).keys())
        model = used[0] if used else (self.requested_model or "unknown")
        usage = out.get("usage") or {}
        self.models_seen.update(used)
        self.model = model
        if cached:
            cached.write_text(json.dumps({"data": data, "model": model,
                                          "input_tokens": usage.get("input_tokens"),
                                          "output_tokens": usage.get("output_tokens")}), encoding="utf-8")
        self.calls.append({"agent": agent, "prompt_version": prompt_version, "model": model,
                           "prompt_sha256": key, "backend": self.backend, "cached": False,
                           "input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens"),
                           "request_id": out.get("session_id")})
        return data


def make_llm(model_env: str | None = None) -> LLM:
    """Pick the backend: READINESS_BACKEND=api (default, pay per token) or claude-code
    (your Claude subscription). Never switches silently."""
    backend = os.environ.get("READINESS_BACKEND", "api").lower()
    model = os.environ.get(model_env) if model_env else None
    if backend in ("claude-code", "claude_code", "subscription"):
        return ClaudeCodeLLM(model=model)
    if backend != "api":
        raise LLMError(f"READINESS_BACKEND must be 'api' or 'claude-code', not {backend!r}")
    return AnthropicLLM(model=model)
