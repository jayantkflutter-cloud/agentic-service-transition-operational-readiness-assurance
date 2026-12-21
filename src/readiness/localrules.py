"""Local rules: an organisation's own readiness rules, taken from its past incidents.

A local rule is an EXTRA criterion (id LOC-nn) that is judged exactly like a built-in one:
the same reviewer prompt, the same quoted-citation requirement, the same roll-up and the
same Challenger checks. What makes it safe to accept is the list of things it cannot do:

- It can only ADD a requirement. Ids are LOC-nn, so it can never replace, relax or switch
  off a built-in criterion, and a pack can never pass by being judged against fewer rules.
- It must carry a source (the incident or review it came from) and a named approver with a
  role and date. A rule with no source or approver is rejected, not warned about.
- The approver must not be the person who submitted the pack. The service owner is the
  one being judged, so they cannot approve the rules they are judged by.
- It is frozen into the review state with a hash. Rework uses that snapshot, never the
  file, so rules cannot change quietly part-way through a review, and the Challenger
  re-checks the hash and the approvals in code.
- It must be re-confirmed. Every rule carries a review date at most 366 days after its approval
  (rules born from an incident tend to outlive the system that caused them). A rule past its
  date is still applied, because dropping it would quietly relax a requirement, but the
  Challenger escalates it so the owner has to re-confirm or retire it.
- The file is trusted configuration written by people, but it is still validated hard:
  one line of plain text per field, no markup characters, a size cap, unknown keys refused.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, timedelta
from pathlib import Path

from .criteria import AREA_NAMES, TIERS, Criterion

MAX_RULES = 20
MAX_TEXT = 300
MAX_EVIDENCE = 200
MAX_REVIEW_DAYS = 366     # a rule must be re-confirmed at least once a year
_ID = re.compile(r"^LOC-\d\d$")
_PLAIN = re.compile(r"^[^\x00-\x1f<>`{}]+$")     # one line, no control chars, no markup or code fences
_RULE_KEYS = {"id", "text", "evidence", "area", "min_tier", "blocking",
              "source", "approved_by", "approver_role", "approved_date", "review_by"}
_FILE_KEYS = {"version", "organisation", "rules"}


class LocalRulesError(ValueError):
    """The rules file was refused. The message lists every problem found."""


def _norm(name: str | None) -> str:
    return re.sub(r"\s+", " ", (name or "").split("(")[0]).strip().casefold()


def rules_hash(rules: list[dict]) -> str:
    body = json.dumps(rules, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _problems(data: object, submitted_by: str | None, as_of: date, check_independence: bool = True) -> list[str]:
    errs: list[str] = []
    if not isinstance(data, dict):
        return ["the file must be a JSON object with 'version', 'organisation' and 'rules'"]
    extra = set(data) - _FILE_KEYS
    if extra:
        errs.append(f"unknown top-level keys: {sorted(extra)}")
    if data.get("version") != 1:
        errs.append("'version' must be 1")
    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        return errs + ["'rules' must be a non-empty list"]
    if len(rules) > MAX_RULES:
        errs.append(f"at most {MAX_RULES} rules per file (each one costs model calls); got {len(rules)}")
    if check_independence and not submitted_by:
        errs.append("cannot confirm approver independence: the pack cover names no 'Submitted by'")
    seen: set[str] = set()
    for n, r in enumerate(rules, 1):
        where = f"rule #{n}"
        if not isinstance(r, dict):
            errs.append(f"{where}: must be an object")
            continue
        rid = r.get("id")
        where = f"rule {rid!r}" if isinstance(rid, str) else where
        if set(r) - _RULE_KEYS:
            errs.append(f"{where}: unknown keys {sorted(set(r) - _RULE_KEYS)}")
        for k in _RULE_KEYS - {"min_tier", "blocking"}:
            v = r.get(k)
            if not isinstance(v, str) or not v.strip():
                errs.append(f"{where}: '{k}' is required and must be a non-empty string")
        if not isinstance(rid, str) or not _ID.match(rid):
            errs.append(f"{where}: id must look like LOC-01 (LOC- plus two digits)")
        elif rid in seen:
            errs.append(f"{where}: duplicate id")
        else:
            seen.add(rid)
        for k, cap in (("text", MAX_TEXT), ("evidence", MAX_EVIDENCE), ("source", 80),
                       ("approved_by", 80), ("approver_role", 80)):
            v = r.get(k)
            if isinstance(v, str) and v.strip():
                if len(v) > cap:
                    errs.append(f"{where}: '{k}' is longer than {cap} characters")
                if not _PLAIN.match(v):
                    errs.append(f"{where}: '{k}' must be one line of plain text (no control characters, "
                                "angle brackets, backticks or braces)")
        if r.get("area") not in AREA_NAMES:
            errs.append(f"{where}: area must be one of {sorted(AREA_NAMES)}")
        if r.get("min_tier", "Low") not in TIERS:
            errs.append(f"{where}: min_tier must be one of {list(TIERS)}")
        if not isinstance(r.get("blocking"), bool):
            errs.append(f"{where}: 'blocking' must be true or false (decide it, there is no default)")
        d, rb = r.get("approved_date"), r.get("review_by")
        approved = None
        try:
            if isinstance(d, str):
                approved = date.fromisoformat(d)
                if approved > as_of:
                    errs.append(f"{where}: approved_date {d} is after the review date {as_of}")
        except ValueError:
            errs.append(f"{where}: approved_date must be YYYY-MM-DD")
        try:
            if isinstance(rb, str):
                due = date.fromisoformat(rb)
                if approved and not approved < due <= approved + timedelta(days=MAX_REVIEW_DAYS):
                    errs.append(f"{where}: review_by {rb} must be after approved_date {d} and within "
                                f"{MAX_REVIEW_DAYS} days of it (rules are re-confirmed at least once a year)")
        except ValueError:
            errs.append(f"{where}: review_by must be YYYY-MM-DD")
        if check_independence and submitted_by and _norm(r.get("approved_by")) == _norm(submitted_by):
            errs.append(f"{where}: approved by {r.get('approved_by')!r}, who submitted this pack. "
                        "Rules must be approved by someone independent of the launch")
    return errs


def load(path: str | Path, submitted_by: str | None, as_of: date) -> dict:
    """Validate a rules file against a pack and return the snapshot stored in the review state."""
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise LocalRulesError(f"{path}: not valid UTF-8 JSON ({e})") from None
    errs = _problems(data, submitted_by, as_of)
    if errs:
        raise LocalRulesError(f"{path} refused:\n  - " + "\n  - ".join(errs))
    rules = [{**r, "min_tier": r.get("min_tier", "Low")} for r in data["rules"]]
    return {"organisation": data.get("organisation", ""), "file": Path(path).name,
            "file_sha256": hashlib.sha256(raw).hexdigest(),
            "rules": rules, "rules_sha256": rules_hash(rules), "applied_for": submitted_by}


DEFAULT_WARN_DAYS = 60


def inspect(path: str | Path, as_of: date) -> dict:
    """Validate a rules file on its own, with no pack: the same checks as `load` except approver
    independence, which needs a pack's submitter. For `local-rules status`, which judges no pack."""
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise LocalRulesError(f"{path}: not valid UTF-8 JSON ({e})") from None
    errs = _problems(data, None, as_of, check_independence=False)
    if errs:
        raise LocalRulesError(f"{path} refused:\n  - " + "\n  - ".join(errs))
    return {"organisation": data.get("organisation", ""), "file": Path(path).name,
            "rules": [{**r, "min_tier": r.get("min_tier", "Low")} for r in data["rules"]]}


def status_rows(rules: list[dict], as_of: date, warn_days: int = DEFAULT_WARN_DAYS) -> list[dict]:
    """One row per rule: days left to its review date and a status. Overdue means the review date has
    passed (the same test the Challenger uses); due_soon means it falls within `warn_days`, today included."""
    rows = []
    for r in rules:
        rb = r.get("review_by")
        left = (date.fromisoformat(rb) - as_of).days if rb else None
        state = ("no_review_date" if left is None else "overdue" if left < 0
                 else "due_soon" if left <= warn_days else "ok")
        rows.append({"id": r["id"], "text": r["text"], "source": r["source"], "min_tier": r.get("min_tier", "Low"),
                     "blocking": r["blocking"], "approved_by": r["approved_by"], "approver_role": r["approver_role"],
                     "approved_date": r["approved_date"], "review_by": rb, "days_left": left, "status": state})
    return sorted(rows, key=lambda x: (x["days_left"] is None, x["days_left"] if x["days_left"] is not None else 0, x["id"]))


def due_soon(snapshot: dict | None, as_of: date, warn_days: int = DEFAULT_WARN_DAYS) -> list[dict]:
    """Rules in a snapshot that are due for review within `warn_days` but not yet overdue."""
    return [r for r in status_rows((snapshot or {}).get("rules", []), as_of, warn_days) if r["status"] == "due_soon"]


def overdue(snapshot: dict | None, as_of: date) -> list[dict]:
    """Rules whose review date has passed at `as_of`. Still applied; reported so a human re-confirms them.
    A rule with no review date (a state made before review dates existed) is never reported as overdue."""
    return [r for r in (snapshot or {}).get("rules", [])
            if r.get("review_by") and as_of > date.fromisoformat(r["review_by"])]


def criteria_of(snapshot: dict | None) -> tuple[Criterion, ...]:
    if not snapshot:
        return ()
    return tuple(Criterion(r["id"], r["text"], r["evidence"], r["min_tier"], r["blocking"],
                           area_key=r["area"], source=r["source"], local=True)
                 for r in snapshot["rules"])


def local_of(state: dict) -> tuple[Criterion, ...]:
    """The local rules frozen into a review state (empty for states made without any)."""
    return criteria_of(state.get("local_rules"))
