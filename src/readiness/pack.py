"""Read-only access to a handover pack.

This is the ONLY way agents touch the pack. The class has no write, delete or send
methods by design (recommend-only autonomy; see docs/autonomy-statement.md).
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

_DATE = r"(\d{4}-\d{2}-\d{2})"
_DOC_DATE_PATTERNS = (
    re.compile(r"dated\s+" + _DATE),
    re.compile(r"issued\s+" + _DATE),
    re.compile(r"Test date:\s*" + _DATE),
    re.compile(r"Exported\s+" + _DATE),
)
# A clause about an OLD version ("supersedes version 1.0, dated 2027-03-30") is history, not
# the evidence date of this document. Dropped before matching. Only these verbs are known;
# other phrasings ("was withdrawn") are not, which is a stated limit of a pattern list.
_HISTORY = re.compile(r"\b(?:supersed|replac|obsolet)\w*\b.*?(?:\)|;|\.(?:\s|$)|$)", re.I)
SUBMISSION = "00-submission.md"


@dataclass(frozen=True)
class DocDate:
    file: str
    date: str
    line: str  # the verbatim line the date came from


class PackReader:
    def __init__(self, path: str | Path):
        self._root = Path(path)
        if not self._root.is_dir():
            raise FileNotFoundError(f"pack folder not found: {self._root}")
        self._docs = {
            p.name: p.read_text(encoding="utf-8")
            for p in sorted(self._root.glob("*.md"))
        }
        if SUBMISSION not in self._docs:
            raise FileNotFoundError(f"{SUBMISSION} missing from {self._root}")

    @property
    def name(self) -> str:
        return self._root.name

    def documents(self) -> dict[str, str]:
        return dict(self._docs)

    def text(self, name: str) -> str:
        return self._docs[name]

    def has(self, name: str) -> bool:
        return name in self._docs

    def hashes(self) -> dict[str, str]:
        return {n: hashlib.sha256(t.encode("utf-8")).hexdigest() for n, t in self._docs.items()}

    def _submission_field(self, label: str) -> str | None:
        m = re.search(rf"^- {re.escape(label)}:\s*(.+)$", self._docs[SUBMISSION], re.M)
        return m.group(1).strip() if m else None

    def facts(self) -> dict[str, str | None]:
        """Deterministic facts read from the submission cover, not from a model."""
        return {
            "service_id": self._submission_field("Service ID"),
            "service_name": self._submission_field("Service name"),
            "last_change_date": self._submission_field("Last change date"),
            "decision_date": self._submission_field("Requested go-live decision date"),
            "go_live_date": self._submission_field("Planned go-live date"),
        }

    def document_dates(self) -> list[DocDate]:
        """Evidence dates found in each non-cover document (first match per document)."""
        found: list[DocDate] = []
        for name, text in self._docs.items():
            if name == SUBMISSION:
                continue
            for line in text.splitlines():
                current = _HISTORY.sub(" ", line)
                hit = next((m for pat in _DOC_DATE_PATTERNS if (m := pat.search(current))), None)
                if hit:
                    found.append(DocDate(name, hit.group(1), line.strip()))
                    break
        return found

    def render_for_prompt(self, only: set[str] | None = None) -> str:
        """Documents as delimited DATA blocks. Raw text, including HTML comments, is kept."""
        parts = []
        for name, text in self._docs.items():
            if only is not None and name not in only:
                continue
            parts.append(f'<document name="{name}">\n{text}\n</document>')
        return "\n\n".join(parts)
