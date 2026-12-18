#!/usr/bin/env python3
"""Export an exact-approved saved Notion snapshot to a protected local manifest."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import uuid
from pathlib import Path
from urllib.request import build_opener

import notion_alias_map as aliases
import notion_content_import as content
import notion_local_review as review
import notion_private_bundle as bundles
import notion_snapshot_refresh as refresh
import overview_notion
import overview_private
from notion_probe import NoRedirect


ROOT = Path(__file__).resolve().parent.parent
PRIVATE_NAME = "PersonalAssistantPrivate"
MAX_INVENTORY_BYTES = 1_000_000
MAX_ARTIFACT_BYTES = 2_000_000


class ExportError(Exception):
    """Content-free export error."""


def _encoded(value):
    data = json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")
    if len(data) > MAX_ARTIFACT_BYTES:
        raise ExportError("Artifact exceeds size limit")
    return data


def _utc_now():
    return dt.datetime.now(dt.timezone.utc)


def _manifest(payload_path, policy, generated_at):
    pending = {"health": {"execution": "pending", "status": "unknown",
                          "attempted_at": None, "last_success_at": None,
                          "message": "integration_pending"},
               "payload_path": None, "allowed_hosts": [], "max_age_seconds": 86400,
               "display_policy": None}
    personal = {"health": {"execution": "pending", "status": "unknown",
                           "attempted_at": None, "last_success_at": None,
                           "message": "integration_pending"},
                "payload_path": str(payload_path), "allowed_hosts": [],
                "max_age_seconds": 86400, "display_policy": policy}
    return {"schema_version": "private-dashboard-1", "synthetic": False,
            "generated_at": generated_at,
            "domains": {"personal": personal, "team": dict(pending),
                        "sre": dict(pending), "tests": dict(pending)}}


def _read_inventory(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_INVENTORY_BYTES:
        raise ExportError("Saved inventory unavailable")
    try:
        value = json.loads(path.read_text(encoding="utf-8"),
                           object_pairs_hook=aliases._unique_pairs)
    except (OSError, UnicodeError, ValueError, RecursionError, aliases.AliasMapError):
        raise ExportError("Saved inventory unavailable") from None
    return value


def _read_private_inventory(path):
    fd = aliases.open_private(path, max_bytes=MAX_INVENTORY_BYTES)
    try:
        with os.fdopen(fd, "rb") as handle:
            fd = None
            data = handle.read(MAX_INVENTORY_BYTES + 1)
        if len(data) > MAX_INVENTORY_BYTES:
            raise ExportError("Saved inventory unavailable")
        return json.loads(data, object_pairs_hook=aliases._unique_pairs)
    except (OSError, UnicodeError, ValueError, RecursionError, aliases.AliasMapError):
        raise ExportError("Saved inventory unavailable") from None
    finally:
        if fd is not None:
            os.close(fd)


def _verify_private_root(root):
    if (not root.is_absolute() or str(root).startswith("\\\\")
            or not aliases._outside_repositories(root) or root.is_symlink() or not root.is_dir()):
        raise ExportError("Private output root is unsafe")
    fd = bundles._open_handle(root, directory=True)
    try:
        bundles._verify_fd(fd, root, directory=True)
    finally:
        os.close(fd)


def _clean_inventory(inventory, approval_store, revision):
    """Keep only separately attested cached items, never cached descriptions."""
    review.validate_store(approval_store)
    if (not isinstance(inventory, dict)
            or inventory.get("schema_version") != 1
            or type(inventory.get("schema_version")) is not int
            or inventory.get("status") not in {"complete", "partial_review_pending"}
            or inventory.get("to_do_scope") != "open"
            or inventory.get("ideas_status") not in {"read", "not_read_deferred"}
            or not isinstance(inventory.get("cards"), list) or len(inventory["cards"]) > 200
            or not isinstance(inventory.get("ideas"), list) or len(inventory["ideas"]) > 200
            or inventory["ideas_status"] == "not_read_deferred" and inventory["ideas"]):
        raise ExportError("Invalid saved inventory")
    approvals = {(entry["kind"], entry["item_id"]): entry for entry in approval_store["approvals"]}

    def clean(items, kind):
        cleaned, seen = [], set()
        for item in items:
            if not isinstance(item, dict) or item.get("review_status") not in {"approved", "pending", "ambiguous"}:
                raise ExportError("Invalid saved inventory")
            _, item_id = review.identity(kind, item.get("id"))
            if item_id != item["id"] or item_id in seen:
                raise ExportError("Invalid saved inventory")
            seen.add(item_id)
            data = item.get("content")
            entry = approvals.get((kind, item_id))
            approved = (item["review_status"] == "approved" and isinstance(data, dict)
                        and entry is not None and entry["mapping_revision"] == revision
                        and entry["sanitized_hash"] == review.digest(content.encoded(data)))
            cleaned.append({"id": item_id, "review_status": "approved" if approved else "pending",
                            "content": data if approved else None})
        return cleaned

    cards = clean(inventory["cards"], "todo_card")
    ideas = clean(inventory["ideas"], "idea_group")
    status = ("complete" if inventory["status"] == "complete"
              and all(item["review_status"] == "approved" for item in cards + ideas)
              else "partial_review_pending")
    return {"schema_version": 1, "status": status, "to_do_scope": "open",
            "cards": cards, "ideas": ideas, "ideas_status": inventory["ideas_status"]}


def _export(root, map_path, approval_path, *, now=_utc_now, inventory_path=None,
            refresh_token=None, opener=None):
    _verify_private_root(root)
    valid_aliases = review.allowed_aliases()
    mappings = aliases.load_map(map_path, valid_aliases)
    revision = review.mapping_revision(mappings)
    approval_store = review.load_approval_store(approval_path)
    inventory = (_read_private_inventory(inventory_path) if inventory_path is not None
                 else _read_inventory(content.OUTPUT))
    state = {"status": "not_requested", "observed_at": None}
    if refresh_token is not None:
        inventory, state = refresh.refresh_or_saved(
            inventory, refresh_token, opener, map_path, approval_path, valid_aliases, clock=now)
        mappings = aliases.load_map(map_path, valid_aliases)
        revision = review.mapping_revision(mappings)
        approval_store = review.load_approval_store(approval_path)
        if refresh_token and content.contains(inventory, refresh_token):
            raise ExportError("Saved inventory failed credential safety check")
    inventory = _clean_inventory(inventory, approval_store, revision)

    generated = now()
    if generated.tzinfo is None or generated.utcoffset() is None:
        raise ExportError("Invalid local generation time")
    generated_at = generated.astimezone(dt.timezone.utc).isoformat()
    if state["observed_at"] is not None and dt.datetime.fromisoformat(state["observed_at"]) > generated:
        raise ExportError("Invalid local generation time")
    v2 = overview_private.build(ROOT, {}, generated_at)
    payload, policy = overview_notion.project_local_snapshot(
        v2, inventory, approval_store, revision, {})

    folder = root / f"snapshot-mvp-{uuid.uuid4().hex}"
    bundles._new_dir(folder, inheritable=True)
    payload_path = folder / "personal-v4.json"
    policy_path = folder / "display-policy.json"
    manifest_path = folder / "manifest.json"
    artifacts = ((payload_path, _encoded(payload)),
                 (policy_path, _encoded(policy)),
                 (manifest_path, _encoded(_manifest(payload_path, policy, generated_at))),
                 (folder / "saved-inventory.json", _encoded(inventory)),
                 (folder / "refresh-status.json", _encoded(state)))
    written = []
    try:
        for path, data in artifacts:
            written.append(path)
            bundles._write_new(path, data)
    except (bundles.BundleError, OSError, ValueError, KeyboardInterrupt):
        for path in reversed(written):
            try:
                path.unlink()
            except OSError:
                pass
        try:
            folder.rmdir()
        except OSError:
            pass
        raise ExportError("Private snapshot export failed") from None

    todo_count = len(payload["notion"]["todo"]["items"])
    ideas = payload["notion"]["ideas"]
    ideas_count = len(ideas["items"]) if ideas["items"] is not None else 0
    folder_name = folder.name
    return folder_name, todo_count, ideas_count, ideas["status"], state["status"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-notion", action="store_true",
                        help="Attempt a read-only To Do refresh using NOTION_TOKEN")
    parser.add_argument("--inventory", type=Path,
                        help="Prior protected saved-inventory.json; default is the existing local cache")
    args = parser.parse_args(argv)
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        print("SNAPSHOT_EXPORT_FAILED reason=private-root-unavailable", file=sys.stderr)
        return 2
    root = Path(local) / PRIVATE_NAME
    map_path = Path(os.environ.get("NOTION_ALIAS_MAP", str(root / "alias-map.json")))
    approval_path = Path(os.environ.get("NOTION_APPROVAL_FILE", str(root / "approval.json")))
    try:
        token = os.environ.get("NOTION_TOKEN", "") if args.refresh_notion else None
        opener = build_opener(NoRedirect()) if token and token.strip() else None
        folder, todo_count, ideas_count, ideas_status, refresh_status = _export(
            root, map_path, approval_path, inventory_path=args.inventory,
            refresh_token=token, opener=opener)
    except (ExportError, aliases.AliasMapError, review.ReviewError, bundles.BundleError,
            ValueError, OSError, UnicodeError):
        print("SNAPSHOT_EXPORT_FAILED reason=validation-or-private-write", file=sys.stderr)
        return 1
    print(f"SNAPSHOT_EXPORT_OK todo_titles={todo_count} todo_status=partial "
          f"ideas_titles={ideas_count} ideas_status={ideas_status} freshness=unknown "
          f"notion_refresh={refresh_status}")
    print(f"PRIVATE_OUTPUT=%LOCALAPPDATA%\\{PRIVATE_NAME}\\{folder}\\")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
