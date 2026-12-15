#!/usr/bin/env python3
"""Private, explicitly approved free-text projection of local Personal records."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import check
MAX_RECORDS = 200
MAX_STEPS = 50
MAX_TEXT = 300
MAX_ITEMS = 200
MAX_APPROVALS = 20000
MAX_INPUT_BYTES = 1_000_000
MAX_OUTPUT_BYTES = 1_000_000
TEXT_KEY = re.compile(r"(?:(?:CH|IMP)-[0-9]{2}:(?:title|step:[0-9]+)|(?:upcoming|leadership|industry|conversation):[0-9]+)")
DIGEST = re.compile(r"[0-9a-f]{64}")


def approvals_from_file(path: Path) -> dict[str, str]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("Invalid approvals source")
    obj = json.loads(path.read_text(encoding="utf-8"))
    validate_approvals(obj)
    return obj["fields"]


def validate_approvals(obj: dict) -> None:
    if (not isinstance(obj, dict) or set(obj) != {"schema_version", "fields"}
            or type(obj["schema_version"]) is not int or obj["schema_version"] != 1
            or not isinstance(obj["fields"], dict) or len(obj["fields"]) > MAX_APPROVALS):
        raise ValueError("Invalid approvals")
    for key, value in obj["fields"].items():
        if not isinstance(key, str) or not TEXT_KEY.fullmatch(key) or not isinstance(value, str) or not DIGEST.fullmatch(value):
            raise ValueError("Invalid approval")


def reviewed_text(key: str, text: str, approvals: dict[str, str]) -> dict:
    if (not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT
            or any(unicodedata.category(char).startswith("C") for char in text)):
        return {"status": "unavailable", "text": None}
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if approvals.get(key) != digest:
        return {"status": "pending", "text": None}
    return {"status": "available", "text": text}


def records(root: Path, approvals: dict[str, str]) -> list[dict]:
    result, seen = [], set()
    for kind, (folder, prefix) in check.RECORD_DIRS.items():
        directory = root / folder
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Record source unavailable")
        for path in sorted(directory.glob("[0-9][0-9]-*.md")):
            if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
                raise ValueError("Invalid record source")
            text = check.read(path)
            fm = check.parse_front_matter(text)
            if not fm:
                raise ValueError("Invalid record metadata")
            rid, status, horizon = fm.get("id"), fm.get("status"), fm.get("horizon")
            if (not isinstance(rid, str) or not re.fullmatch(rf"{prefix}-{path.name[:2]}", rid)
                    or rid in seen or status not in check.STATUSES[kind] or horizon not in check.HORIZONS):
                raise ValueError("Invalid record metadata")
            seen.add(rid)
            if status in check.CLOSED or status == "legacy" or horizon not in ("now", "next", "later"):
                continue
            categories = fm.get("focus", [])
            if not isinstance(categories, list) or len(categories) > len(check.FOCUS) or any(
                    category not in check.FOCUS for category in categories) or len(set(categories)) != len(categories):
                raise ValueError("Invalid focus categories")
            steps = check.parse_roadmap(text)
            if steps is None:
                steps = []
                roadmap_status = "unavailable"
            else:
                roadmap_status = "available"
            if len(steps) > MAX_STEPS:
                raise ValueError("Too many roadmap steps")
            rows, step_ids = [], set()
            for step in steps:
                step_id = step["id"]
                if (not re.fullmatch(re.escape(rid) + r"\.[0-9]+", step_id)
                        or step_id in step_ids or step["status"] not in check.STEP_STATUSES):
                    raise ValueError("Invalid roadmap")
                step_ids.add(step_id)
                if step["status"] in ("done", "dropped"):
                    continue
                rows.append({"id": step_id, "status": step["status"],
                             "description": reviewed_text(
                                 f"{rid}:step:{step_id.rsplit('.', 1)[1]}", step["step"], approvals),
                             "notion_status": "unknown"})
            chosen = next((row["id"] for row in rows if row["status"] == "doing"), None)
            if chosen is None:
                chosen = next((row["id"] for row in rows if row["status"] == "next"), None)
            title = check.title_of(text, kind)
            if title == "(untitled)":
                raise ValueError("Record title unavailable")
            result.append({"id": rid, "kind": kind, "horizon": horizon, "record_status": status,
                           "title": reviewed_text(f"{rid}:title", title, approvals),
                           "focus": categories, "roadmap_status": roadmap_status,
                           "steps": rows if roadmap_status == "available" else None,
                           "next_step_id": chosen, "notion_status": "unknown"})
            if len(result) > MAX_RECORDS:
                raise ValueError("Too many records")
    return sorted(result, key=lambda row: row["id"])


def source_file(root: Path, relative: str) -> str:
    path = root / relative
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
        raise ValueError("Invalid source")
    return check.read(path)


def upcoming(root: Path, approvals: dict[str, str]) -> list[dict]:
    text = source_file(root, "state/now.md")
    match = re.search(r"^## Upcoming[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match:
        raise ValueError("Missing Upcoming section")
    lines = re.findall(r"^\s*[-*]\s+(\S.*)$", match.group(1), re.M)
    if len(lines) > MAX_ITEMS:
        raise ValueError("Too many upcoming items")
    return [{"text": reviewed_text(f"upcoming:{i}", line.strip(), approvals)}
            for i, line in enumerate(lines)]


def signals(root: Path, approvals: dict[str, str]) -> list[dict]:
    entries = []
    for kind, filename in (("leadership", "context/leadership-direction.md"),
                           ("industry", "context/industry-signals.md")):
        text = source_file(root, filename)
        matches = re.findall(r"^### (\d{4}-\d{2}-\d{2}) — (.+)$", text, re.M)
        for i, (date, title) in enumerate(matches):
            if not valid_date(date):
                raise ValueError("Invalid signal date")
            entries.append({"kind": kind, "date": date,
                            "title": reviewed_text(f"{kind}:{i}", title.strip(), approvals)})
    folder = root / "context" / "discovery-calls"
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Invalid signal source")
    for i, path in enumerate(sorted(folder.glob("20*.md"))):
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INPUT_BYTES:
            raise ValueError("Invalid signal source")
        text = check.read(path)
        metadata = check.parse_front_matter(text)
        date = metadata.get("date") if metadata else None
        if not isinstance(date, str) or not valid_date(date):
            raise ValueError("Invalid signal metadata")
        heading = re.search(r"^# (.+)$", text, re.M)
        title = re.sub(r"^\d{4}-\d{2}-\d{2}\s*-\s*", "", heading.group(1)) if heading else ""
        entries.append({"kind": "conversation", "date": date,
                        "title": reviewed_text(f"conversation:{i}", title.strip(), approvals)})
    if len(entries) > MAX_ITEMS:
        raise ValueError("Too many signals")
    return entries


def valid_date(value: str) -> bool:
    try:
        return bool(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)) and dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def collect(read, generated_at: str) -> dict:
    try:
        rows = read()
    except (OSError, UnicodeError, ValueError):
        return {"status": "error", "observed_at": None, "freshness": "unknown", "items": None,
                "message": "Local source unavailable or invalid"}
    return {"status": "available", "observed_at": generated_at, "freshness": "unknown",
            "items": rows, "message": None}


def build(root: Path, approvals: dict[str, str], generated_at: str | None = None) -> dict:
    validate_approvals({"schema_version": 1, "fields": approvals})
    generated_at = generated_at or dt.datetime.now(dt.timezone.utc).isoformat()
    result = {"schema_version": 2, "generated_at": generated_at, "audience": "private-dashboard",
              "plan": collect(lambda: records(root, approvals), generated_at),
              "upcoming": collect(lambda: upcoming(root, approvals), generated_at),
              "signals": collect(lambda: signals(root, approvals), generated_at),
              "notion": {"status": "unavailable", "message": "Notion source unavailable"},
              "provenance": {"plan": ["challenges", "improvements"], "upcoming": ["upcoming"],
                             "signals": ["leadership", "industry", "conversations"]}, "links": []}
    validate(result)
    if len(json.dumps(result, ensure_ascii=True).encode("utf-8")) > MAX_OUTPUT_BYTES:
        raise ValueError("Private Overview exceeds size limit")
    return result


def validate_text(value: dict) -> None:
    if not isinstance(value, dict) or set(value) != {"status", "text"}:
        raise ValueError("Invalid reviewed text")
    if value["status"] == "available":
        text = value["text"]
        if (not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT
                or any(unicodedata.category(char).startswith("C") for char in text)):
            raise ValueError("Invalid text")
    elif value["status"] not in ("pending", "unavailable") or value["text"] is not None:
        raise ValueError("Invalid text status")


def validate(model: dict) -> None:
    """Validate the bounded private-only contract; does not review source sensitivity."""
    try:
        if (not isinstance(model, dict) or set(model) != {"schema_version", "generated_at", "audience", "plan", "upcoming", "signals", "notion", "provenance", "links"}
                or type(model["schema_version"]) is not int or model["schema_version"] != 2
                or model["audience"] != "private-dashboard"
                or model["provenance"] != {"plan": ["challenges", "improvements"], "upcoming": ["upcoming"],
                                           "signals": ["leadership", "industry", "conversations"]}
                or model["links"] != [] or model["notion"] != {"status": "unavailable", "message": "Notion source unavailable"}):
            raise ValueError("Invalid private overview")
        timestamp = dt.datetime.fromisoformat(model["generated_at"])
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("Invalid timestamp")
        if len(json.dumps(model, ensure_ascii=True, allow_nan=False).encode("utf-8")) > MAX_OUTPUT_BYTES:
            raise ValueError("Private Overview exceeds size limit")
        for name in ("upcoming", "signals"):
            part = model[name]
            validate_section(part, model["generated_at"], MAX_ITEMS)
            if part["status"] == "error":
                continue
            for item in part["items"]:
                if name == "upcoming":
                    if not isinstance(item, dict) or set(item) != {"text"}:
                        raise ValueError("Invalid upcoming item")
                    validate_text(item["text"])
                else:
                    if (not isinstance(item, dict) or set(item) != {"kind", "date", "title"}
                            or item["kind"] not in ("leadership", "industry", "conversation")
                            or not isinstance(item["date"], str) or not valid_date(item["date"])):
                        raise ValueError("Invalid signal")
                    validate_text(item["title"])
        plan = model["plan"]
        validate_section(plan, model["generated_at"], MAX_RECORDS)
        if not isinstance(plan, dict) or set(plan) != {"status", "observed_at", "freshness", "items", "message"} or plan["freshness"] != "unknown":
            raise ValueError("Invalid plan")
        if plan["status"] == "error":
            return
        if (plan["status"] != "available" or plan["observed_at"] != model["generated_at"]
                or plan["message"] is not None or not isinstance(plan["items"], list) or len(plan["items"]) > MAX_RECORDS):
            raise ValueError("Invalid plan result")
        ids = []
        for row in plan["items"]:
            if not isinstance(row, dict) or set(row) != {"id", "kind", "horizon", "record_status", "title", "focus", "roadmap_status", "steps", "next_step_id", "notion_status"}:
                raise ValueError("Invalid record")
            kind = row["kind"]
            if kind not in check.RECORD_DIRS:
                raise ValueError("Invalid kind")
            prefix = check.RECORD_DIRS[kind][1]
            if (not isinstance(row["id"], str) or not re.fullmatch(prefix + r"-[0-9]{2}", row["id"])
                    or row["record_status"] not in check.STATUSES[kind]
                    or row["record_status"] in check.CLOSED | {"legacy"} or row["horizon"] not in ("now", "next", "later")
                    or row["notion_status"] != "unknown" or not isinstance(row["focus"], list)
                    or any(focus not in check.FOCUS for focus in row["focus"])
                    or len(set(row["focus"])) != len(row["focus"])):
                raise ValueError("Invalid record metadata")
            ids.append(row["id"])
            validate_text(row["title"])
            if row["roadmap_status"] == "unavailable":
                if row["steps"] is not None or row["next_step_id"] is not None:
                    raise ValueError("Invalid missing roadmap")
                continue
            if row["roadmap_status"] != "available" or not isinstance(row["steps"], list) or len(row["steps"]) > MAX_STEPS:
                raise ValueError("Invalid roadmap")
            step_ids = []
            for step in row["steps"]:
                if (not isinstance(step, dict) or set(step) != {"id", "status", "description", "notion_status"}
                        or not isinstance(step["id"], str) or not re.fullmatch(re.escape(row["id"]) + r"\.[0-9]+", step["id"])
                        or step["status"] not in ("doing", "next", "later", "blocked")
                        or step["notion_status"] != "unknown"):
                    raise ValueError("Invalid roadmap step")
                step_ids.append(step["id"])
                validate_text(step["description"])
            chosen = next((s["id"] for s in row["steps"] if s["status"] == "doing"), None)
            if chosen is None:
                chosen = next((s["id"] for s in row["steps"] if s["status"] == "next"), None)
            if len(set(step_ids)) != len(step_ids) or row["next_step_id"] != chosen:
                raise ValueError("Invalid next step")
        if ids != sorted(set(ids)):
            raise ValueError("Invalid record ordering")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed private overview") from exc


def validate_section(part: dict, generated: str, limit: int) -> None:
    if not isinstance(part, dict) or set(part) != {"status", "observed_at", "freshness", "items", "message"} or part["freshness"] != "unknown":
        raise ValueError("Invalid section")
    if part["status"] == "error":
        if (part["observed_at"], part["items"], part["message"]) != (None, None, "Local source unavailable or invalid"):
            raise ValueError("Invalid source error")
    elif (part["status"] != "available" or part["observed_at"] != generated or part["message"] is not None
          or not isinstance(part["items"], list) or len(part["items"]) > limit):
        raise ValueError("Invalid source section")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--approvals", type=Path)
    args = parser.parse_args(argv)
    try:
        approvals = approvals_from_file(args.approvals) if args.approvals else {}
        model = build(args.root, approvals)
    except (OSError, UnicodeError, ValueError):
        print("Invalid private Overview configuration", file=sys.stderr)
        return 2
    json.dump(model, sys.stdout, ensure_ascii=True, allow_nan=False)
    sys.stdout.write("\n")
    return 1 if any(model[name]["status"] == "error" for name in ("plan", "upcoming", "signals")) else 0


if __name__ == "__main__":
    raise SystemExit(main())
