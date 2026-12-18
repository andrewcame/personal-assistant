#!/usr/bin/env python3
"""Opt-in noninteractive suite wrapper for the Personal Notion refresh."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
import time
from pathlib import Path


MAX_RESULT_BYTES = 2_000_000
READY_TIMEOUT_SECONDS = 30


class RefreshFailed(Exception):
    """Content-free signal to the suite runner."""


def _produce(inventory_path, include_presentation, token):
    """Return only the protected projection and fixed refresh evidence."""
    from urllib.request import build_opener
    import notion_alias_map as aliases
    import notion_local_review as review
    import notion_private_bundle as bundles
    import notion_snapshot_export as export
    from notion_probe import NoRedirect

    if (inventory_path is None or not inventory_path.is_absolute()
            or inventory_path.is_symlink() or not inventory_path.is_file()):
        return "configuration_error", None, None
    if not token.strip():
        return "auth_required", None, None
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return "configuration_error", None, None
    root = Path(local) / export.PRIVATE_NAME
    map_path = Path(os.environ.get("NOTION_ALIAS_MAP", str(root / "alias-map.json")))
    approval_path = Path(os.environ.get("NOTION_APPROVAL_FILE", str(root / "approval.json")))
    try:
        folder, _, _, _, status = export._export(
            root, map_path, approval_path, inventory_path=inventory_path,
            refresh_token=token, opener=build_opener(NoRedirect()))
        if status != "refreshed":
            return status, None, None
        if (not isinstance(folder, str) or not folder.startswith("snapshot-mvp-")
                or len(folder) != len("snapshot-mvp-") + 32
                or any(c not in "0123456789abcdef" for c in folder[len("snapshot-mvp-"):])):
            raise ValueError("Invalid export")

        def read_artifact(name):
            fd = aliases.open_private(root / folder / name, max_bytes=export.MAX_ARTIFACT_BYTES)
            with os.fdopen(fd, "rb") as handle:
                data = handle.read(export.MAX_ARTIFACT_BYTES + 1)
            if len(data) > export.MAX_ARTIFACT_BYTES:
                raise ValueError("Invalid export")
            return json.loads(data, object_pairs_hook=aliases._unique_pairs)

        state = read_artifact("refresh-status.json")
        if (not isinstance(state, dict) or set(state) != {"status", "observed_at"}
                or state["status"] != "refreshed" or not isinstance(state["observed_at"], str)):
            raise ValueError("Invalid refresh evidence")
        projection = read_artifact("personal-v4.json") if include_presentation else None
        if include_presentation and (not isinstance(projection, dict)
                                     or type(projection.get("schema_version")) is not int
                                     or projection["schema_version"] != 4):
            raise ValueError("Invalid projection")
        return status, projection, state["observed_at"]
    except (export.ExportError, aliases.AliasMapError, review.ReviewError,
            bundles.BundleError, ValueError, OSError, UnicodeError, RecursionError):
        return "configuration_error", None, None


def _presentation_config(path):
    import notion_alias_map as aliases

    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_size > 10000:
        raise ValueError("Invalid presentation configuration")
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=aliases._unique_pairs)
    except aliases.AliasMapError:
        raise ValueError("Invalid presentation configuration") from None
    if (not isinstance(cfg, dict) or set(cfg) != {"schema_version", "view_model_version"}
            or type(cfg["schema_version"]) is not int or cfg["schema_version"] != 1
            or type(cfg["view_model_version"]) is not int or cfg["view_model_version"] != 4):
        raise ValueError("Invalid presentation configuration")


def _timestamp(value):
    parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Invalid observation time")
    return parsed


def run_adapter(argv=None, *, env=None, producer=None, timeout=READY_TIMEOUT_SECONDS):
    """Run only after the harness provides its ready marker."""
    token = os.environ.pop("NOTION_TOKEN", "")
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--no-ai", action="store_true", required=True)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--presentation-config", type=Path)
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2
    env = os.environ if env is None else env
    attempt = env.get("AC_HARNESS_ATTEMPT_ID", "")
    ready = env.get("AC_HARNESS_READY_PATH", "")
    output = env.get("AC_HARNESS_RESULT_PATH", "")
    presentation = env.get("AC_HARNESS_PRESENTATION_PATH", "")
    if (env.get("AC_HARNESS_AI") != "disabled"
            or env.get("AC_HARNESS_NONINTERACTIVE") != "1"
            or not isinstance(attempt, str) or not attempt or len(attempt) > 256
            or any(ord(char) < 32 or ord(char) == 127 for char in attempt)
            or not ready or not output or bool(args.presentation_config) != bool(presentation)):
        return 2
    ready_path, result_path = Path(ready), Path(output)
    presentation_path = Path(presentation) if presentation else None
    if (not ready_path.is_absolute() or not result_path.is_absolute() or ready_path == result_path
            or presentation_path is not None and not presentation_path.is_absolute()):
        return 2

    deadline = time.monotonic() + timeout
    while not ready_path.is_file():
        if time.monotonic() >= deadline:
            return 2
        time.sleep(0.05)

    # Import and initialize state only after the harness grants the ready marker.
    try:
        from ac_harness.contracts import validate
        from ac_harness.runner import Observation, run
        from ac_harness.store import StateConfig, Store, atomic_json

        if (result_path.is_symlink() or not result_path.parent.is_dir()
                or result_path.parent.is_symlink()):
            return 2
        if (result_path.resolve() == ready_path.resolve()
                or result_path.exists() and os.path.samefile(result_path, ready_path)):
            return 2
        if presentation_path is not None:
            _presentation_config(args.presentation_config)
            if (presentation_path.exists() or presentation_path.is_symlink()
                    or not presentation_path.parent.is_dir() or presentation_path.parent.is_symlink()
                    or presentation_path.resolve() in {
                        result_path.resolve(), ready_path.resolve(), args.presentation_config.resolve()}
                    or presentation_path.resolve().is_relative_to(Path(__file__).resolve().parent.parent)):
                return 2
        reason = "configuration_error"
        projection, observed_at = None, None
        invoke = producer or (lambda inventory, include: _produce(inventory, include, token))

        def todo(_config, _context):
            nonlocal reason, projection, observed_at
            status, projection, observed_at = invoke(args.inventory, presentation_path is not None)
            reason = {"auth_required": "auth_required", "auth_expired": "auth_expired",
                      "source_unavailable": "source_unavailable",
                      "invalid_source": "configuration_error",
                      "configuration_error": "configuration_error"}.get(status, "configuration_error")
            if status != "refreshed":
                raise RefreshFailed()
            reason = None
            return Observation()

        def ideas(_config, _context):
            raise RefreshFailed()

        with tempfile.TemporaryDirectory(dir=result_path.parent) as temporary:
            root = Path(temporary)
            store = Store(StateConfig("personal", root / "state", root / "session"))
            envelope = run({"notion_todo": todo, "ideas": ideas}, {}, store, only=["notion_todo"])
            if envelope["checks"]["notion_todo"]["collection"] == "failed":
                envelope["checks"]["notion_todo"]["diagnostics"] = ["Notion refresh failed"]
            else:
                observed = _timestamp(observed_at)
                if not _timestamp(envelope["started_at"]) <= observed <= _timestamp(envelope["completed_at"]):
                    raise ValueError("Invalid observation time")
                envelope["checks"]["notion_todo"]["observed_at"] = observed_at
                envelope["checks"]["notion_todo"]["freshness"] = (
                    "stale" if _timestamp(envelope["completed_at"]) - observed > dt.timedelta(days=1)
                    else "fresh")
            validate(envelope)
            if envelope["checks"]["notion_todo"]["collection"] != "observed" and reason is None:
                reason = "configuration_error"
            payload = {"adapter_schema_version": 1, "attempt_id": attempt, "ai_invocations": 0,
                       "result": envelope, "reason": reason, "brief": []}
            encoded = json.dumps(payload, ensure_ascii=True, indent=2, allow_nan=False).encode("utf-8") + b"\n"
            if len(encoded) > MAX_RESULT_BYTES:
                return 2
            if presentation_path is not None and reason is None:
                if (not isinstance(projection, dict)
                        or type(projection.get("schema_version")) is not int
                        or projection["schema_version"] != 4
                        or not _timestamp(envelope["started_at"]) <= _timestamp(projection["generated_at"])
                        <= _timestamp(envelope["completed_at"])):
                    raise ValueError("Invalid presentation")
                wrapper = {"schema_version": 1, "source": "personal",
                           "suite_run_id": envelope["run_id"], "payload": projection}
                sidecar = json.dumps(wrapper, ensure_ascii=True, allow_nan=False).encode("utf-8")
                if len(sidecar) > MAX_RESULT_BYTES:
                    return 2
                with presentation_path.open("xb") as handle:
                    handle.write(sidecar)
            atomic_json(result_path, payload)
        return 0
    except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return 2


if __name__ == "__main__":
    raise SystemExit(run_adapter())
