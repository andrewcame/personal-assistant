#!/usr/bin/env python3
"""Opt-in local review prototype; no Notion access or publication."""
from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
import uuid
from pathlib import Path

from notion_alias_map import AliasMapError, MAX_TEXT, _unique_pairs, load_map, open_private, suggest


ROOT = Path(__file__).resolve().parent.parent
MAX_STORE = 1_000_000
KINDS = {"task_title", "idea_block", "todo_card", "todo_description", "idea_group"}
HEX = re.compile(r"[0-9a-f]{64}")
ATTESTATION = {"decision": "approved", "method": "local_console", "version": 1}
BULK_ATTESTATION = {"decision": "approved", "method": "local_console_ideas_bulk", "version": 1}


class ReviewError(Exception):
    """Content-free error safe to display."""


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def identity(kind, item_id):
    if not isinstance(kind, str) or kind not in KINDS or not isinstance(item_id, str):
        raise ReviewError("Invalid review item")
    try:
        return kind, str(uuid.UUID(item_id))
    except ValueError:
        raise ReviewError("Invalid review item") from None


def mapping_revision(mappings):
    return digest(json.dumps(mappings, ensure_ascii=True, separators=(",", ":")))


def candidate(kind, item_id, original, mappings):
    kind, item_id = identity(kind, item_id)
    if (not isinstance(original, str) or not original.strip() or len(original) > MAX_TEXT
            or any(unicodedata.category(char).startswith("C") for char in original)):
        raise ReviewError("Invalid review content")
    proposal = suggest(original, mappings)
    if proposal["status"] != "proposed":
        raise ReviewError("Ambiguous alias match; review cannot continue")
    return {"kind": kind, "item_id": item_id, "original_hash": digest(original),
            "sanitized_hash": digest(proposal["text"]), "mapping_revision": mapping_revision(mappings)}, proposal["text"]


def _read_line(console):
    line = console.readline(MAX_TEXT + 2)
    if not line or len(line) > MAX_TEXT + 1 or not line.endswith("\n"):
        raise ReviewError("Review input unavailable or too long")
    return line.rstrip("\r\n")


def prompt_review(console_in, console_out, original, sanitized):
    """Show content only on the opt-in local console and require explicit attestation."""
    console_out.write("Original:\n" + original + "\n\nProposed:\n" + sanitized + "\n\n")
    console_out.write(
        "Check both texts yourself. Ensure the proposal has no real names, prohibited "
        "people-process details or other sensitive material. Unknown names are not detected. "
        "Type APPROVE to attest you reviewed this exact item; anything else rejects it: "
    )
    console_out.flush()
    return _read_line(console_in) == "APPROVE"


def validate_store(value):
    if (not isinstance(value, dict) or set(value) != {"schema_version", "approvals"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1
            or not isinstance(value["approvals"], list) or len(value["approvals"]) > 10000):
        raise ReviewError("Invalid approval file")
    seen = set()
    for entry in value["approvals"]:
        if not isinstance(entry, dict) or set(entry) != {
            "kind", "item_id", "original_hash", "sanitized_hash", "mapping_revision", "attestation"
        } or entry["attestation"] not in (ATTESTATION, BULK_ATTESTATION) \
                or type(entry["attestation"].get("version")) is not int:
            raise ReviewError("Invalid approval file")
        kind, item_id = identity(entry["kind"], entry["item_id"])
        if entry["attestation"] == BULK_ATTESTATION and kind != "idea_group":
            raise ReviewError("Invalid approval file")
        if item_id != entry["item_id"] or (kind, item_id) in seen:
            raise ReviewError("Invalid approval file")
        seen.add((kind, item_id))
        if any(not isinstance(entry[key], str) or not HEX.fullmatch(entry[key])
               for key in ("original_hash", "sanitized_hash", "mapping_revision")):
            raise ReviewError("Invalid approval file")
    return value


def read_store(handle):
    handle.seek(0)
    data = handle.read(MAX_STORE + 1)
    if len(data) > MAX_STORE:
        raise ReviewError("Invalid approval file")
    if not data:
        return {"schema_version": 1, "approvals": []}
    try:
        return validate_store(json.loads(data, object_pairs_hook=_unique_pairs))
    except (ValueError, UnicodeDecodeError, RecursionError, AliasMapError):
        raise ReviewError("Invalid approval file") from None


def _approved(store, kind, item_id, original, mappings):
    validate_store(store)
    candidate_record, _ = candidate(kind, item_id, original, mappings)
    return any(all(entry[key] == value for key, value in candidate_record.items())
               for entry in store["approvals"])


def load_approval_store(path):
    """Read an ACL-checked approval file while holding its lock."""
    import msvcrt

    fd = open_private(path, max_bytes=MAX_STORE)
    locked = False
    try:
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        locked = True
        with os.fdopen(fd, "rb", closefd=False) as handle:
            return read_store(handle)
    except OSError:
        raise ReviewError("Cannot read approval file") from None
    finally:
        try:
            if locked:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(fd)


def approved(path, map_path, valid_aliases, kind, item_id, original):
    """Recheck a private approval file against the exact current input and mapping."""
    try:
        if os.path.samefile(path, map_path):
            raise ReviewError("Approval file must be separate")
    except OSError:
        raise ReviewError("Cannot verify private files") from None
    mappings = load_map(map_path, valid_aliases)
    return _approved(load_approval_store(path), kind, item_id, original, mappings)


def _record_approval(path, record):
    """Write only an explicitly reviewed attestation; malformed stores fail closed."""
    _record_approvals(path, [record], ATTESTATION)


def _record_approvals(path, records, attestation):
    """Write explicitly attested items together under the private file lock."""
    import msvcrt

    if attestation not in (ATTESTATION, BULK_ATTESTATION):
        raise ReviewError("Invalid approval attestation")
    fd = open_private(path, writable=True, max_bytes=MAX_STORE)
    locked = False
    try:
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        locked = True
        with os.fdopen(fd, "r+b", closefd=False) as handle:
            store = read_store(handle)
            entries = [{**record, "attestation": dict(attestation)} for record in records]
            keys = {(entry["kind"], entry["item_id"]) for entry in entries}
            store["approvals"] = [
                old for old in store["approvals"]
                if (old["kind"], old["item_id"]) not in keys
            ] + entries
            validate_store(store)
            encoded = json.dumps(store, ensure_ascii=True, separators=(",", ":")).encode("ascii")
            if len(encoded) > MAX_STORE:
                raise ReviewError("Approval file is full")
            handle.seek(0)
            handle.write(encoded)
            handle.truncate()
            handle.flush()
            os.fsync(handle.fileno())
    except OSError:
        raise ReviewError("Cannot update approval file") from None
    finally:
        try:
            if locked:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(fd)


def review_and_record(path, map_path, valid_aliases, kind, item_id, original, console_in, console_out):
    try:
        if os.path.samefile(path, map_path):
            raise ReviewError("Approval file must be separate")
    except OSError:
        raise ReviewError("Cannot verify private files") from None
    mappings = load_map(map_path, valid_aliases)
    record, sanitized = candidate(kind, item_id, original, mappings)
    if not prompt_review(console_in, console_out, original, sanitized):
        return False
    if mapping_revision(load_map(map_path, valid_aliases)) != record["mapping_revision"]:
        raise ReviewError("Alias map changed during review")
    _record_approval(path, record)
    return True


def allowed_aliases():
    text = (ROOT / "context" / "people.md").read_text(encoding="utf-8")
    lines = text.splitlines()
    aliases = set()
    index = 0

    def cells(line):
        line = line.strip()
        if not (line.startswith("|") and line.endswith("|")):
            return []
        return [cell.strip() for cell in line[1:-1].split("|")]

    while index < len(lines) - 1:
        header = [cell.lower() for cell in cells(lines[index])]
        divider = cells(lines[index + 1])
        if (len(header) != 5 or header[:2] != ["alias", "role"]
                or header[2] not in {"area", "organisation"} or header[3:] != ["status", "notes"]
                or len(divider) != 5 or any(not re.fullmatch(r":?-{3,}:?", cell) for cell in divider)):
            index += 1
            continue
        index += 2
        while index < len(lines) and lines[index].strip().startswith("|"):
            row = cells(lines[index])
            if (len(row) != 5 or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,15}", row[0])
                    or row[0].lower() == "alias" or row[0] in aliases):
                raise ReviewError("Invalid alias table")
            aliases.add(row[0])
            index += 1
    if not aliases:
        raise ReviewError("Alias list unavailable")
    return aliases


def main():
    # Device handles reject redirected input/output; no content reaches chat streams.
    try:
        with open("CONIN$", "r", encoding="utf-8") as console_in, \
                open("CONOUT$", "w", encoding="utf-8") as console_out:
            if not console_in.isatty() or not console_out.isatty():
                raise ReviewError("A local interactive console is required")
            console_out.write("Experimental local review; no Notion access or publication.\n")
            console_out.write("Private map path: ")
            console_out.flush()
            map_path = Path(_read_line(console_in))
            console_out.write("Private approval file path: ")
            console_out.flush()
            approval_path = Path(_read_line(console_in))
            valid_aliases = allowed_aliases()
            console_out.write("Item type (task_title or idea_block): ")
            console_out.flush()
            kind = _read_line(console_in)
            console_out.write("Notion item ID: ")
            console_out.flush()
            item_id = _read_line(console_in)
            console_out.write("Paste the exact single-line item text: ")
            console_out.flush()
            original = _read_line(console_in)
            if not review_and_record(approval_path, map_path, valid_aliases, kind, item_id, original,
                                     console_in, console_out):
                console_out.write("\nNot approved; nothing recorded.\n")
                return 0
            console_out.write("\nApproval recorded locally; nothing published.\n")
            return 0
    except (OSError, UnicodeError, ReviewError, AliasMapError):
        try:
            with open("CONOUT$", "w", encoding="utf-8") as console_out:
                console_out.write("\nReview could not be completed; nothing published.\n")
        except OSError:
            pass
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
