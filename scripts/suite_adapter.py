#!/usr/bin/env python3
"""Read-only Personal suite adapter; exports aggregate record counts only."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
import time
import uuid
from pathlib import Path

import check


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def record_counts(root: Path) -> dict:
    counts = {"total": 0, "by_kind": {}, "by_horizon": {}, "by_status": {}}
    seen = set()
    for kind, (folder, prefix) in check.RECORD_DIRS.items():
        directory = root / folder
        if not directory.is_dir():
            raise ValueError("Record source unavailable")
        for path in sorted(directory.glob("[0-9][0-9]-*.md")):
            fm = check.parse_front_matter(check.read(path))
            if not fm:
                raise ValueError("Invalid record")
            record_id, status, horizon = fm.get("id"), fm.get("status"), fm.get("horizon")
            if (not isinstance(record_id, str)
                    or not re.fullmatch(rf"{prefix}-{path.name[:2]}", record_id)
                    or record_id in seen
                    or status not in check.STATUSES[kind]
                    or horizon not in check.HORIZONS):
                raise ValueError("Invalid record metadata")
            seen.add(record_id)
            counts["total"] += 1
            for key, value in (("by_kind", kind), ("by_status", status), ("by_horizon", horizon)):
                counts[key][value] = counts[key].get(value, 0) + 1
    return counts


def failed_check(diagnostic: str) -> dict:
    return {"outcome": "failed", "collection": "failed", "status": "unknown",
            "observed_at": None, "freshness": "missing", "duration_seconds": 0.0,
            "findings": [], "changes": [], "data": {}, "provenance": [],
            "diagnostics": [diagnostic]}


def make_result(root: Path) -> dict:
    started, monotonic = now(), time.monotonic()
    try:
        counts = record_counts(root)
        finding = {"check": "records", "status": "ok", "title": "Local record counts collected",
                   "detail": "Counts describe record metadata, not current task or Notion coverage.",
                   "metrics": {}, "link": ""}
        records = {"outcome": "success", "collection": "observed", "status": "ok",
                   "observed_at": now(), "freshness": "fresh", "duration_seconds": 0.0,
                   "findings": [finding], "changes": [], "data": counts, "provenance": [],
                   "diagnostics": []}
    except (OSError, UnicodeError, ValueError):
        records = failed_check("Local record source unavailable or invalid")
    notion = failed_check("Notion source is not configured for unattended read-only collection")
    checks = {"records": records, "notion": notion}
    observed = int(records["collection"] == "observed")
    return {
        "schema_version": 1, "source": "personal", "run_id": uuid.uuid4().hex,
        "started_at": started, "completed_at": now(),
        "duration_seconds": round(time.monotonic() - monotonic, 6),
        "outcome": "partial" if observed else "failed", "status": "unknown",
        "coverage": {"configured": 2, "observed": observed, "complete": False},
        "checks": checks, "findings": records["findings"], "changes": [],
        "data": {"personal": {name: entry["data"] for name, entry in checks.items()}},
        "diagnostics": ["Incomplete collection; Notion is unavailable"],
    }


def presentation_config(path: Path) -> dict:
    if not path.is_absolute() or path.is_symlink() or not path.is_file() or path.stat().st_size > 10000:
        raise ValueError("Invalid presentation configuration")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(cfg, dict) or type(cfg.get("schema_version")) is not int
            or cfg["schema_version"] != 1 or type(cfg.get("view_model_version")) is not int):
        raise ValueError("Invalid presentation configuration")
    if cfg["view_model_version"] == 1 and set(cfg) == {"schema_version", "view_model_version"}:
        return cfg
    if (cfg["view_model_version"] == 2 and set(cfg) == {"schema_version", "view_model_version", "approvals_path"}
            and isinstance(cfg["approvals_path"], str) and Path(cfg["approvals_path"]).is_absolute()):
        return cfg
    raise ValueError("Invalid presentation configuration")


def publish_presentation(config_path: Path, output: Path, result_path: Path,
                         root: Path, result: dict, ready_path: Path) -> None:
    if (not output.is_absolute() or output.exists() or output.is_symlink()
            or output.resolve() in (result_path.resolve(), ready_path.resolve(), config_path.resolve())
            or output.resolve().is_relative_to(root.resolve())):
        raise ValueError("Invalid private presentation destination")
    cfg = presentation_config(config_path)
    if result["checks"]["records"]["collection"] != "observed":
        raise ValueError("Local record source unavailable")
    if cfg["view_model_version"] == 1:
        import overview_adapter
        model = overview_adapter.build(root)
    else:
        import overview_private
        approval_path = Path(cfg["approvals_path"])
        if output.resolve() == approval_path.resolve():
            raise ValueError("Invalid private presentation destination")
        approvals = overview_private.approvals_from_file(approval_path)
        model = overview_private.build(root, approvals)
    wrapper = {"schema_version": 1, "source": "personal", "suite_run_id": result["run_id"], "payload": model}
    encoded = json.dumps(wrapper, ensure_ascii=True, allow_nan=False).encode("utf-8")
    if len(encoded) > 2_000_000:
        raise ValueError("Presentation too large")
    try:
        with output.open("xb") as handle:
            handle.write(encoded)
    except OSError:
        # A partial exclusive write cannot be accepted as a valid JSON sidecar.
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-ai", action="store_true", required=True)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--presentation-config", type=Path)
    args = parser.parse_args(argv)
    if os.environ.get("AC_HARNESS_AI") != "disabled" or os.environ.get("AC_HARNESS_NONINTERACTIVE") != "1":
        print("Suite requires disabled AI and noninteractive mode", file=sys.stderr)
        return 2
    attempt = os.environ.get("AC_HARNESS_ATTEMPT_ID")
    ready = os.environ.get("AC_HARNESS_READY_PATH")
    output = os.environ.get("AC_HARNESS_RESULT_PATH")
    presentation = os.environ.get("AC_HARNESS_PRESENTATION_PATH")
    if not attempt or not ready or not output:
        print("Suite protocol environment is incomplete", file=sys.stderr)
        return 2
    if bool(args.presentation_config) != bool(presentation):
        print("Private presentation configuration is incomplete", file=sys.stderr)
        return 2
    deadline = time.monotonic() + 30
    while not Path(ready).is_file():
        if time.monotonic() >= deadline:
            print("Suite ready marker was not supplied", file=sys.stderr)
            return 2
        time.sleep(0.05)

    payload = {"adapter_schema_version": 1, "attempt_id": attempt, "ai_invocations": 0,
               "result": make_result(args.root), "reason": "source_unavailable", "brief": []}
    target = Path(output)
    if args.presentation_config is not None:
        try:
            publish_presentation(args.presentation_config, Path(presentation), target, args.root,
                                 payload["result"], Path(ready))
        except (OSError, UnicodeError, ValueError):
            print("Unable to generate private Personal presentation", file=sys.stderr)
            return 2
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                         prefix=".personal-result-", delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=True, allow_nan=False)
        os.replace(temporary, target)
    except OSError:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        print("Unable to publish Personal suite result", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
