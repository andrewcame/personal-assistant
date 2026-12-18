#!/usr/bin/env python3
"""Opt-in noninteractive suite wrapper for the Personal Notion refresh."""
from __future__ import annotations

import argparse
import os
import sys
import tempfile
import time
from pathlib import Path


MAX_RESULT_BYTES = 2_000_000
READY_TIMEOUT_SECONDS = 30


class RefreshFailed(Exception):
    """Content-free signal to the suite runner."""


def _produce(inventory_path):
    """Attempt a protected local export and return only its fixed refresh status."""
    from urllib.request import build_opener
    import notion_alias_map as aliases
    import notion_local_review as review
    import notion_private_bundle as bundles
    import notion_snapshot_export as export
    from notion_probe import NoRedirect

    token = os.environ.get("NOTION_TOKEN", "")
    if not token.strip():
        return "auth_required"
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return "configuration_error"
    root = Path(local) / export.PRIVATE_NAME
    map_path = Path(os.environ.get("NOTION_ALIAS_MAP", str(root / "alias-map.json")))
    approval_path = Path(os.environ.get("NOTION_APPROVAL_FILE", str(root / "approval.json")))
    try:
        _, _, _, _, status = export._export(
            root, map_path, approval_path, inventory_path=inventory_path,
            refresh_token=token, opener=build_opener(NoRedirect()))
    except (export.ExportError, aliases.AliasMapError, review.ReviewError,
            bundles.BundleError, ValueError, OSError, UnicodeError):
        return "configuration_error"
    return status


def run_adapter(argv=None, *, env=None, producer=None, timeout=READY_TIMEOUT_SECONDS):
    """Run only after the harness provides its ready marker; no presentation sidecar."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--no-ai", action="store_true", required=True)
    parser.add_argument("--inventory", type=Path)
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
            or not ready or not output):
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
        import json

        if (result_path.is_symlink() or not result_path.parent.is_dir()
                or result_path.parent.is_symlink()):
            return 2
        if (result_path.resolve() == ready_path.resolve()
                or result_path.exists() and os.path.samefile(result_path, ready_path)):
            return 2
        if presentation_path is not None and (
                result_path.resolve() == presentation_path.resolve()
                or result_path.exists() and presentation_path.exists()
                and os.path.samefile(result_path, presentation_path)):
            return 2
        reason = "configuration_error"
        invoke = producer or _produce

        def todo(_config, _context):
            nonlocal reason
            status = invoke(args.inventory)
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
            validate(envelope)
            if envelope["checks"]["notion_todo"]["collection"] != "observed" and reason is None:
                reason = "configuration_error"
            payload = {"adapter_schema_version": 1, "attempt_id": attempt, "ai_invocations": 0,
                       "result": envelope, "reason": reason, "brief": []}
            encoded = json.dumps(payload, ensure_ascii=True, indent=2, allow_nan=False).encode("utf-8") + b"\n"
            if len(encoded) > MAX_RESULT_BYTES:
                return 2
            atomic_json(result_path, payload)
        return 0
    except (ImportError, OSError, ValueError, TypeError):
        return 2


if __name__ == "__main__":
    raise SystemExit(run_adapter())
