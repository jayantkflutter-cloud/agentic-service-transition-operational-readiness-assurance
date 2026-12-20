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


# A placeholder that is being MENTIONED (in quotes, backticks or a fenced code block) is
# documentation, not unfinished content. Mentions are masked before matching. A quoted token
# that is the WHOLE value of a table cell is still a placeholder, so a table cell is kept
# when its entire content is a (quoted) placeholder token.
_FENCE = re.compile(r"^[ \t]*```.*?^[ \t]*```[ \t]*$", re.S | re.M)
_QUOTED = re.compile(
    r'"[^"\n]*"|\u201c[^\u201d\n]*\u201d|\u2018[^\u2019\n]*\u2019|`[^`\n]*`'
    r"|(?<!\w)'[^'\n]+'(?!\w)")
_WHOLE_CELL = re.compile(r"^[\s\"'`\u201c\u201d\u2018\u2019]*(TBD|TBC|TODO|XXX)[\s\"'`\u201c\u201d\u2018\u2019.]*$")


def _mask_fences(text: str) -> str:
    """Blank out fenced code blocks, keeping the line count so line quotes still line up."""
    return _FENCE.sub(lambda m: "\n".join("" for _ in m.group(0).splitlines()), text)


def _mask_line(line: str) -> str:
    if line.lstrip().startswith("|"):
        cells = line.split("|")
        return "|".join(c if _WHOLE_CELL.match(c) else _QUOTED.sub(" ", c) for c in cells)
    return _QUOTED.sub(" ", line)


def _line_hits(text: str, pattern: re.Pattern[str]) -> list[str]:
    """Lines of `text` where `pattern` matches outside quotes, inline code and fenced code."""
    masked = _mask_fences(text).splitlines()
    original = text.splitlines()
    return [orig.strip() for orig, m in zip(original, masked) if pattern.search(_mask_line(m))]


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
