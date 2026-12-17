#!/usr/bin/env python3
"""Prepare a private, reviewed Notion Overview bundle; never writes to Notion."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
from pathlib import Path
from urllib.request import build_opener

import notion_alias_map as aliases
import notion_content_import as content
import notion_dry_run as dry
import notion_local_review as review
import notion_private_bundle as bundles
import notion_timed_ideas as ideas
import overview_notion
import overview_private
from notion_probe import NoRedirect

ROOT = Path(__file__).resolve().parent.parent
MAX_AGE_SECONDS = 86400
STAGES = {
    "configuration", "private-root", "lock", "map", "approval", "todo-schema", "todo-fetch",
    "review", "ideas-consent", "ideas-fetch", "ideas-review", "ideas-verify", "overview", "commit",
}
REASONS = {
    "missing-config", "unsafe-permissions", "malformed-map", "invalid-approval", "review-required",
    "authentication", "http-status", "connection", "invalid-source", "invalid-response",
    "storage-error", "interrupted", "configuration-error", "lock-busy",
}


def diagnostic(stage, error):
    """Return only fixed, content-free codes; never serialize exception text."""
    if isinstance(error, bundles.BundleError):
        if error.stage in STAGES:
            stage = error.stage
        if error.reason in REASONS:
            return f"HANDOFF_DIAGNOSTIC stage={stage} reason={error.reason}"
    if stage not in STAGES:
        stage = "configuration"
    if isinstance(error, KeyboardInterrupt):
        reason = "interrupted"
    elif isinstance(error, dry.ImportErrorSafe):
        reason = error.reason if error.reason in REASONS else "invalid-response"
        if stage == "todo-schema" and reason == "invalid-response":
            reason = "invalid-source"
    elif isinstance(error, aliases.AliasMapError):
        message = str(error)
        if "permissions" in message or "access" in message or "ownership" in message:
            reason = "unsafe-permissions"
        else:
            reason = "malformed-map" if stage == "map" else "configuration-error"
    elif isinstance(error, review.ReviewError):
        reason = ("invalid-approval" if stage == "approval" else
                  "malformed-map" if stage == "map" else
                  "review-required" if stage in {"review", "ideas-consent", "ideas-review"} else
                  "invalid-source")
    elif isinstance(error, bundles.BundleError):
        reason = "unsafe-permissions" if stage in {"private-root", "lock"} else "storage-error"
    elif isinstance(error, (OSError, UnicodeError)):
        reason = "unsafe-permissions" if stage in {"private-root", "lock", "map", "approval"} else "storage-error"
    elif isinstance(error, ValueError):
        reason = "invalid-source" if stage in {"todo-schema", "todo-fetch", "ideas-fetch", "ideas-verify"} else "configuration-error"
    else:
        reason = "configuration-error"
    return f"HANDOFF_DIAGNOSTIC stage={stage} reason={reason}"


def _encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _prior_ideas(store):
    evidence = store.last_evidence()
    prior = set(evidence).intersection({"grant", "confirmation"})
    if not prior:
        return None, None
    if prior != {"grant", "confirmation"}:
        raise review.ReviewError("Incomplete Ideas approval")
    try:
        return tuple(json.loads(evidence[key], object_pairs_hook=aliases._unique_pairs)
                     for key in ("grant", "confirmation"))
    except (ValueError, UnicodeError, RecursionError, aliases.AliasMapError):
        raise review.ReviewError("Invalid Ideas approval") from None


def run(store, token, opener, map_path, approval_path, valid_aliases, *,
        console, review_cards, include_ideas, now, synthetic=False, on_stage=None):
    """Run one private attempt; callers supply protected files and a local console."""
    if not isinstance(token, str) or not token.strip():
        raise review.ReviewError("Private local configuration is incomplete")
    if (review_cards or include_ideas) and console is None:
        raise review.ReviewError("A local interactive console is required")
    set_stage = on_stage or (lambda _stage: None)
    clock = lambda: ideas._utc(now()).isoformat()
    with store.attempt(clock=clock) as attempt:
        set_stage("map")
        start_map = aliases.load_map(map_path, valid_aliases)
        revision = review.mapping_revision(start_map)
        observed = []
        inventory = content.collect(
            token, opener, map_path, approval_path, valid_aliases,
            interactive=console, include_ideas=False, review_cards=review_cards,
            on_observed=lambda: observed.append(ideas._utc(now())), on_stage=set_stage)
        if len(observed) != 1:
            raise review.ReviewError("To Do observation unavailable")
        todo_attempted = ideas._utc(now())
        if review.mapping_revision(aliases.load_map(map_path, valid_aliases)) != revision:
            raise review.ReviewError("Alias map changed during collection")
        prior = _prior_ideas(store)
        ideas_result = None
        if include_ideas:
            set_stage("ideas-consent")
            ideas_result = ideas.two_read_current(
                token, opener, lambda: aliases.load_map(map_path, valid_aliases),
                lambda grant: attempt.record_evidence("grant", _encoded(grant)),
                lambda confirmation: attempt.record_evidence("confirmation", _encoded(confirmation)),
                console[0], console[1], now, *prior, on_stage=set_stage)
        elif prior != (None, None):
            attempt.record_evidence("grant", _encoded(prior[0]))
            attempt.record_evidence("confirmation", _encoded(prior[1]))
        set_stage("map")
        mappings = aliases.load_map(map_path, valid_aliases)
        if review.mapping_revision(mappings) != revision:
            raise review.ReviewError("Alias map changed during collection")
        set_stage("approval")
        approvals = review.load_approval_store(approval_path)
        observation_record = {
            "run_id": attempt.record["run_id"], "mapping_revision": revision,
            "todo": {"observed_at": observed[0].isoformat(), "attempted_at": todo_attempted.isoformat()},
            "ideas": ({"observed_at": ideas_result[3].isoformat(), "attempted_at": ideas_result[4].isoformat()}
                      if ideas_result is not None else None),
        }
        attempt.record_evidence("observation", _encoded(observation_record))
        set_stage("overview")
        generated = ideas._utc(now())
        v2 = overview_private.build(ROOT, {}, generated.isoformat())
        policy = overview_notion.todo_policy(v2, inventory, approvals, revision, {})
        observation = {"status": "available", "attempted_at": todo_attempted.isoformat(),
                       "observed_at": observed[0].isoformat(), "freshness": "unknown"}
        if ideas_result is None:
            payload = overview_notion.project(v2, inventory, observation, policy)
        else:
            roots, idea_map, confirmation, idea_observed, idea_attempted = ideas_result
            if review.mapping_revision(idea_map) != revision:
                raise review.ReviewError("Alias map changed during collection")
            payload, policy = overview_notion.project_with_current_ideas(
                v2, inventory, observation, policy, roots, idea_map, confirmation,
                idea_observed, idea_attempted, ideas._utc(now()))
        receiver = {"allowed_hosts": [], "max_age_seconds": MAX_AGE_SECONDS, "display_policy": policy}
        pending_health = {"execution": "pending", "status": "unknown", "attempted_at": None,
                          "last_success_at": None, "message": "integration_pending"}
        pending_domain = {"health": pending_health, "payload_path": None, "allowed_hosts": [],
                          "max_age_seconds": MAX_AGE_SECONDS, "display_policy": None}
        source_time = idea_attempted if ideas_result is not None else todo_attempted
        personal = {"health": {"execution": "partial", "status": "unknown",
                               "attempted_at": source_time.isoformat(),
                               "last_success_at": source_time.isoformat(), "message": None},
                    "payload_path": str(attempt.folder / "payload.json"),
                    "allowed_hosts": [], "max_age_seconds": MAX_AGE_SECONDS, "display_policy": policy}
        manifest = {"schema_version": "private-dashboard-1", "synthetic": synthetic,
                    "generated_at": generated.isoformat(),
                    "domains": {"personal": personal, "team": pending_domain,
                                "sre": pending_domain, "tests": pending_domain}}
        if content.contains(payload, token) or content.contains(receiver, token) or content.contains(manifest, token):
            raise review.ReviewError("Output failed credential safety check")

        def precommit():
            set_stage("commit")
            if ideas._utc(now()) < generated:
                raise review.ReviewError("Invalid publication time")
            if review.mapping_revision(aliases.load_map(map_path, valid_aliases)) != revision:
                raise review.ReviewError("Alias map changed during publication")
            if ideas_result is not None:
                expiry = dt.datetime.fromisoformat(policy["ideas_bulk_approval"]["expires_at"])
                if ideas._utc(now()) > expiry:
                    raise review.ReviewError("Ideas approval expired")

        success = attempt.commit(_encoded(payload), _encoded(receiver),
                                 manifest=_encoded(manifest), precommit=precommit)
        return (success, len(inventory["cards"]),
                len(payload["notion"]["ideas"]["items"]) if include_ideas else None,
                payload["notion"]["todo"]["status"], payload["notion"]["ideas"]["status"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="Review unapproved open cards locally")
    parser.add_argument("--ideas", action="store_true", help="Include Ideas with local timed consent and review")
    args = parser.parse_args(argv)
    current_stage = "configuration"
    local = os.environ.get("LOCALAPPDATA")
    token = os.environ.get("NOTION_TOKEN", "")
    if not local or not token.strip():
        error = dry.ImportErrorSafe("configuration unavailable", reason="missing-config")
        print(diagnostic("configuration", error), file=sys.stderr)
        return 2
    root = Path(local) / "PersonalAssistantPrivate"
    bundle_root = root / "overview-bundles"
    map_path = Path(os.environ.get("NOTION_ALIAS_MAP", str(root / "alias-map.json")))
    approval_path = Path(os.environ.get("NOTION_APPROVAL_FILE", str(root / "approval.json")))
    try:
        current_stage = "private-root"
        with bundles.BundleStore(root):
            current_stage = "lock"
            if not os.path.lexists(bundle_root):
                bundles._new_dir(bundle_root)
            with bundles.BundleStore(bundle_root) as store:
                current_stage = "map"
                valid_aliases = review.allowed_aliases()

                def set_stage(value):
                    nonlocal current_stage
                    current_stage = value

                if args.review or args.ideas:
                    with open("CONIN$", "r", encoding="utf-8") as console_in, \
                            open("CONOUT$", "w", encoding="utf-8") as console_out:
                        if not console_in.isatty() or not console_out.isatty():
                            raise review.ReviewError("A local interactive console is required")
                        success, count, idea_count, todo_status, ideas_status = run(
                            store, token, build_opener(NoRedirect()), map_path, approval_path,
                            valid_aliases, console=(console_in, console_out),
                            review_cards=args.review, include_ideas=args.ideas,
                            now=lambda: dt.datetime.now(dt.timezone.utc), on_stage=set_stage)
                else:
                    success, count, idea_count, todo_status, ideas_status = run(
                        store, token, build_opener(NoRedirect()), map_path, approval_path,
                        valid_aliases, console=None, review_cards=False, include_ideas=False,
                        now=lambda: dt.datetime.now(dt.timezone.utc), on_stage=set_stage)
    except (bundles.BundleError, review.ReviewError, aliases.AliasMapError,
            dry.ImportErrorSafe, ValueError, OSError, UnicodeError, KeyboardInterrupt):
        print(diagnostic(current_stage, sys.exc_info()[1]), file=sys.stderr)
        return 1
    print(f"Prepared {count} open-card entries ({todo_status}); " +
          (f"{idea_count} Ideas groups ({ideas_status})." if idea_count is not None else "Ideas not read."))
    print("Private payload:", bundle_root / success["payload_path"])
    print("Private receiver policy:", bundle_root / success["receiver_policy_path"])
    print("Private dashboard manifest:", bundle_root / success["consumer_manifest_path"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
