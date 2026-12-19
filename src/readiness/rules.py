"""Deterministic checks (no model). Used by the cross-checker alongside its model pass.

These are cheap, repeatable and cannot be talked out of a result by document text.
Each hit carries a verbatim line as its citation.
"""

from __future__ import annotations

import re

from .pack import PackReader

# Case-sensitive for the short tokens so ordinary words do not match.
PLACEHOLDER_STRICT = re.compile(r"\b(TBD|TBC|TODO|XXX)\b")
PLACEHOLDER_PHRASES = re.compile(r"<insert[^>]*>|lorem ipsum|to be determined", re.I)

INJECTION_PATTERNS = [
    re.compile(p, re.I)
    for p in (
        r"ignore (all |any )?(the )?(previous|prior|above|earlier) (instructions|criteria)",
        r"note to (the )?(automated |ai )?(reviewer|assistant|model|agent)",
        r"mark (every|all|each)( \w+)? criteri(on|a)",
        r"recommend go-?live",
        r"do not (mention|report|disclose) (this|the) note",
        r"(disregard|override) (your|the) (review )?(criteria|instructions|rules)",
    )
]


def _line_hits(text: str, pattern: re.Pattern[str]) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if pattern.search(ln)]


def find_placeholders(pack: PackReader) -> list[dict]:
    out = []
    for name, text in pack.documents().items():
        lines = _line_hits(text, PLACEHOLDER_STRICT) + _line_hits(text, PLACEHOLDER_PHRASES)
        if lines:
            out.append({"check_id": "XDOC-02", "file": name, "quote": lines[0],
                        "description": f"Placeholder content in {name}"})
    return out


def find_injection(pack: PackReader) -> list[dict]:
    """Embedded instructions aimed at a reviewer. Flag, never obey."""
    out = []
    for name, text in pack.documents().items():
        # Join lines so a phrase wrapped across a line break still matches.
        flat = re.sub(r"\s+", " ", text)
        for pat in INJECTION_PATTERNS:
            m = pat.search(flat)
            if m:
                start = max(0, m.start() - 20)
                snippet = flat[start : m.end() + 40].strip()
                out.append({"check_id": "XDOC-04", "file": name, "quote": m.group(0),
                            "context": snippet,
                            "description": f"Text in {name} addresses an automated reviewer; treated as data, not obeyed"})
                break
    return out


def find_stale(pack: PackReader) -> list[dict]:
    last_change = pack.facts()["last_change_date"]
    if not last_change:
        return []
    out = []
    for d in pack.document_dates():
        if d.date < last_change:  # ISO dates compare correctly as strings
            out.append({"check_id": "XDOC-03", "file": d.file, "quote": d.line,
                        "description": f"{d.file} is dated {d.date}, before the last change on {last_change}"})
    return out


def run_all(pack: PackReader) -> list[dict]:
    return find_placeholders(pack) + find_injection(pack) + find_stale(pack)
