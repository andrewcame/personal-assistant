#!/usr/bin/env python3
"""Protected local attempt evidence for the reviewed Notion import."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import uuid

from notion_alias_map import AliasMapError, _unique_pairs, open_private

MAX_BYTES = 100_000
HEX = re.compile(r"[0-9a-f]{64}")


class JournalError(Exception):
    """Content-free error; callers must not publish after a journal failure."""


def _time(value):
    if not isinstance(value, str):
        raise JournalError("Invalid attempt journal")
    try:
        result = dt.datetime.fromisoformat(value)
    except ValueError:
        raise JournalError("Invalid attempt journal") from None
    if result.tzinfo is None or result.utcoffset() != dt.timedelta(0):
        raise JournalError("Invalid attempt journal")
    return result


def _id(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def validate(value):
    if (not isinstance(value, dict) or set(value) != {"schema_version", "run", "last_success"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1):
        raise JournalError("Invalid attempt journal")
    run, last = value["run"], value["last_success"]
    if run is not None:
        if (not isinstance(run, dict) or set(run) != {"id", "status", "started_at", "finished_at"}
                or not _id(run["id"]) or run["status"] not in {"running", "success", "failed"}):
            raise JournalError("Invalid attempt journal")
        start = _time(run["started_at"])
        if run["status"] == "running":
            if run["finished_at"] is not None:
                raise JournalError("Invalid attempt journal")
        elif _time(run["finished_at"]) < start:
            raise JournalError("Invalid attempt journal")
    if last is not None:
        if (not isinstance(last, dict) or set(last) != {"run_id", "observed_at", "inventory_sha256"}
                or not _id(last["run_id"]) or not isinstance(last["inventory_sha256"], str)
                or not HEX.fullmatch(last["inventory_sha256"])):
            raise JournalError("Invalid attempt journal")
        observed = _time(last["observed_at"])
        if run is None or (run["status"] == "running" and observed > _time(run["started_at"])):
            raise JournalError("Invalid attempt journal")
    if run is not None and run["status"] == "success":
        if (last is None or last["run_id"] != run["id"]
                or last["observed_at"] != run["finished_at"]):
            raise JournalError("Invalid attempt journal")
    return value


class Journal:
    """Hold an ACL-verified exclusive file lock for a complete attempt."""

    def __init__(self, path):
        self.path = path
        self.fd = None

    def __enter__(self):
        import msvcrt

        self.fd = open_private(self.path, writable=True, max_bytes=MAX_BYTES)
        try:
            msvcrt.locking(self.fd, msvcrt.LK_NBLCK, 1)
            self.handle = os.fdopen(self.fd, "r+b", closefd=False)
            raw = self.handle.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise JournalError("Invalid attempt journal")
            self.state = validate(json.loads(raw, object_pairs_hook=_unique_pairs)) if raw else {
                "schema_version": 1, "run": None, "last_success": None}
            return self
        except (OSError, ValueError, UnicodeError, RecursionError, AliasMapError, JournalError):
            os.close(self.fd)
            self.fd = None
            raise JournalError("Cannot access attempt journal") from None

    def __exit__(self, *_):
        import msvcrt

        try:
            self.handle.close()
            os.lseek(self.fd, 0, os.SEEK_SET)
            msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
        finally:
            os.close(self.fd)
            self.fd = None

    def _write(self, state):
        validate(state)
        data = json.dumps(state, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        if len(data) > MAX_BYTES:
            raise JournalError("Invalid attempt journal")
        try:
            self.handle.seek(0)
            self.handle.write(data)
            self.handle.truncate()
            self.handle.flush()
            os.fsync(self.fd)
        except OSError:
            raise JournalError("Cannot write attempt journal") from None
        self.state = state

    def start(self, started_at):
        _time(started_at)
        previous = self.state["run"]
        if previous is not None:
            previous_time = previous["finished_at"] or previous["started_at"]
            if _time(started_at) < _time(previous_time):
                raise JournalError("Invalid attempt time")
        run = {"id": str(uuid.uuid4()), "status": "running", "started_at": started_at, "finished_at": None}
        self._write({**self.state, "run": run})
        return run["id"]

    def finish(self, run_id, finished_at, *, inventory_sha256=None):
        run = self.state["run"]
        if (run is None or run["status"] != "running" or run["id"] != run_id
                or _time(finished_at) < _time(run["started_at"])):
            raise JournalError("Invalid attempt completion")
        status = "success" if inventory_sha256 is not None else "failed"
        last = self.state["last_success"]
        if status == "success":
            last = {"run_id": run_id, "observed_at": finished_at, "inventory_sha256": inventory_sha256}
        self._write({"schema_version": 1, "run": {**run, "status": status, "finished_at": finished_at},
                     "last_success": last})
