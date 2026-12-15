#!/usr/bin/env python3
"""Build a metadata-only Personal Overview view model without Notion access."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

import check

VERSION = 1
NOTION_SECTIONS = {"focus": "notion-todo", "todo": "notion-todo", "ideas": "notion-ideas"}
SOURCES = {"focus": ["notion-todo"], "todo": ["notion-todo"], "ideas": ["notion-ideas"],
           "plan": ["challenges", "improvements"], "dates": ["upcoming"],
           "signals": ["leadership", "industry", "conversations"]}
DATE = re.compile(r"(?<!\d)(\d{4}-\d{2}-\d{2})(?!\d)")
HEADING = re.compile(r"^### (\d{4}-\d{2}-\d{2})(?:\s|$)", re.MULTILINE)


def valid_date(value: str) -> bool:
    try:
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)) and dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def section(status: str, observed_at: str | None, provenance: list[dict],
            items: list | None, message: str | None) -> dict:
    return {"status": status, "observed_at": observed_at, "freshness": "unknown",
            "provenance": provenance, "items": items, "message": message}


def provenance(name: str) -> list[dict]:
    return [{"source": value, "href": None} for value in SOURCES[name]]


def local_file(root: Path, relative: str) -> str:
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise ValueError("Source unavailable")
    return check.read(path)


def plan(root: Path) -> list[dict]:
    items, seen = [], set()
    for kind, (folder, prefix) in check.RECORD_DIRS.items():
        directory = root / folder
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError("Source unavailable")
        for path in sorted(directory.glob("[0-9][0-9]-*.md")):
            if path.is_symlink() or not path.is_file():
                raise ValueError("Invalid source")
            fm = check.parse_front_matter(check.read(path))
            if not fm:
                raise ValueError("Invalid record")
            rid, status, horizon = fm.get("id"), fm.get("status"), fm.get("horizon")
            if (not isinstance(rid, str) or not re.fullmatch(rf"{prefix}-{path.name[:2]}", rid)
                    or rid in seen or status not in check.STATUSES[kind] or horizon not in check.HORIZONS):
                raise ValueError("Invalid record metadata")
            seen.add(rid)
            if status not in check.CLOSED and status != "legacy" and horizon in ("now", "next", "later"):
                items.append({"id": rid, "kind": kind, "horizon": horizon,
                              "record_status": status, "notion_status": "unknown"})
    return sorted(items, key=lambda item: item["id"])


def dates(root: Path) -> list[dict]:
    text = local_file(root, "state/now.md")
    match = re.search(r"^## Upcoming[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match:
        raise ValueError("Upcoming section unavailable")
    found = set(DATE.findall(match.group(1)))
    if not all(valid_date(value) for value in found):
        raise ValueError("Invalid date")
    return [{"date": value} for value in sorted(found)]


def signals(root: Path) -> list[dict]:
    items = []
    for name, path in (("leadership", "context/leadership-direction.md"),
                       ("industry", "context/industry-signals.md")):
        text = local_file(root, path)
        values = HEADING.findall(text)
        if not all(valid_date(value) for value in values):
            raise ValueError("Invalid signal date")
        items.append({"kind": name, "count": len(values), "latest_date": max(values, default=None)})
    folder = root / "context" / "discovery-calls"
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError("Source unavailable")
    values = []
    for path in folder.glob("20*.md"):
        if path.is_symlink() or not path.is_file():
            raise ValueError("Invalid source")
        fm = check.parse_front_matter(check.read(path))
        date = fm.get("date") if fm else None
        if not isinstance(date, str) or not valid_date(date):
            raise ValueError("Invalid signal metadata")
        values.append(date)
    items.append({"kind": "conversations", "count": len(values), "latest_date": max(values, default=None)})
    return items


def build(root: Path, generated_at: str | None = None) -> dict:
    generated_at = generated_at or dt.datetime.now(dt.timezone.utc).isoformat()
    sections = {
        key: section("unavailable", None, provenance(key), None,
                     "Notion source unavailable")
        for key in NOTION_SECTIONS
    }
    sources = {
        "plan": plan,
        "dates": dates,
        "signals": signals,
    }
    for name, read in sources.items():
        try:
            items = read(root)
        except (OSError, UnicodeError, ValueError):
            sections[name] = section("error", None, provenance(name), None, "Local source unavailable or invalid")
        else:
            sections[name] = section("available", generated_at, provenance(name), items, None)
    model = {"schema_version": VERSION, "generated_at": generated_at, "sections": sections}
    validate(model)
    return model


def validate(model: dict) -> None:
    """Reject unsupported, unsafe, ambiguous, or incorrectly shaped v1 payloads."""
    try:
        if set(model) != {"schema_version", "generated_at", "sections"} or type(model["schema_version"]) is not int or model["schema_version"] != VERSION:
            raise ValueError("Invalid Overview version")
        generated = dt.datetime.fromisoformat(model["generated_at"])
        if generated.tzinfo is None or generated.utcoffset() is None:
            raise ValueError("Overview timestamp must have a timezone")
        sections = model["sections"]
        if not isinstance(sections, dict) or set(sections) != set(SOURCES):
            raise ValueError("Invalid Overview sections")
        for name, entry in sections.items():
            if (not isinstance(entry, dict) or set(entry) !=
                    {"status", "observed_at", "freshness", "provenance", "items", "message"}
                    or entry["freshness"] != "unknown" or entry["provenance"] != provenance(name)):
                raise ValueError("Invalid Overview section")
            status = entry["status"]
            if name in NOTION_SECTIONS:
                if (status, entry["observed_at"], entry["items"], entry["message"]) != (
                        "unavailable", None, None, "Notion source unavailable"):
                    raise ValueError("Notion source must be unavailable")
                continue
            if status == "error":
                if (entry["observed_at"], entry["items"], entry["message"]) != (
                        None, None, "Local source unavailable or invalid"):
                    raise ValueError("Invalid failed source")
                continue
            if status != "available" or entry["observed_at"] != model["generated_at"] or entry["message"] is not None or not isinstance(entry["items"], list):
                raise ValueError("Invalid available source")
            items = entry["items"]
            if name == "plan":
                ids = set()
                for item in items:
                    if not isinstance(item, dict) or set(item) != {"id", "kind", "horizon", "record_status", "notion_status"}:
                        raise ValueError("Invalid plan item")
                    kind = item["kind"]
                    if kind not in check.RECORD_DIRS:
                        raise ValueError("Invalid plan kind")
                    prefix = check.RECORD_DIRS[kind][1]
                    rid = item["id"]
                    if (not isinstance(rid, str) or not re.fullmatch(rf"{prefix}-[0-9]{{2}}", rid)
                            or rid in ids or item["horizon"] not in ("now", "next", "later")
                            or item["record_status"] not in check.STATUSES[kind]
                            or item["record_status"] in check.CLOSED | {"legacy"}
                            or item["notion_status"] != "unknown"):
                        raise ValueError("Invalid plan metadata")
                    ids.add(rid)
                if [item["id"] for item in items] != sorted(ids):
                    raise ValueError("Invalid plan ordering")
            elif name == "dates":
                values = []
                for item in items:
                    if (not isinstance(item, dict) or set(item) != {"date"}
                            or not isinstance(item["date"], str) or not valid_date(item["date"])):
                        raise ValueError("Invalid date item")
                    values.append(item["date"])
                if values != sorted(set(values)):
                    raise ValueError("Invalid date ordering")
            else:
                if len(items) != 3:
                    raise ValueError("Invalid signal items")
                for item, kind in zip(items, ("leadership", "industry", "conversations")):
                    if (not isinstance(item, dict) or set(item) != {"kind", "count", "latest_date"}
                            or item["kind"] != kind or type(item["count"]) is not int or item["count"] < 0
                            or (item["count"] == 0) != (item["latest_date"] is None)
                            or (item["latest_date"] is not None and
                                (not isinstance(item["latest_date"], str) or not valid_date(item["latest_date"])))):
                        raise ValueError("Invalid signal item")
    except (TypeError, KeyError, AttributeError) as exc:
        raise ValueError("Malformed Overview model") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args(argv)
    model = build(args.root)
    json.dump(model, sys.stdout, ensure_ascii=True, allow_nan=False)
    sys.stdout.write("\n")
    return 1 if any(s["status"] == "error" for s in model["sections"].values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
