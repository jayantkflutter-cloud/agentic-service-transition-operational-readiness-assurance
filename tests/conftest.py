"""Shared test helpers: a scripted fake model driven by the answer keys.

The fake stands in for the model so the pipeline's own logic (required sets, citation
rules, gate, rework) can be tested without an API key. It says nothing about how well
a real model performs; that is what the phase 5 evaluation measures.
"""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACKS = {p.name[:7]: p for p in (ROOT / "data" / "packs").iterdir()}
KEYS = {k.stem: json.loads(k.read_text(encoding="utf-8"))
        for k in (ROOT / "data" / "answer_keys").glob("*.json")}


from readiness.oracle import OracleLLM as FakeLLM  # noqa: E402


@pytest.fixture
def fake_for():
    return lambda sid, **kw: FakeLLM(KEYS[sid], **kw)
