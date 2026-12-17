#!/usr/bin/env python3
"""Refresh approved To Do content in memory without modifying Notion or approvals."""
from __future__ import annotations

import datetime as dt

import notion_alias_map as aliases
import notion_content_import as content
import notion_dry_run as dry
import notion_local_review as review


def _utc(clock):
    value = clock()
    if not isinstance(value, dt.datetime) or value.utcoffset() != dt.timedelta(0):
        raise review.ReviewError("Invalid local clock")
    return value


def refresh_todo(cached, token, opener, map_path, approval_path, valid_aliases, *,
                 clock=lambda: dt.datetime.now(dt.timezone.utc)):
    """Return a reviewed inventory and content-free result; never persist raw content.

    The saved Ideas are carried forward untouched, not fetched. A source
    observation refers only to the To Do query, never to the saved Ideas.
    """
    if not isinstance(token, str) or not token.strip():
        return cached, {"status": "auth_required", "observed_at": None}
    if opener is None:
        raise review.ReviewError("Notion transport is unavailable")

    mappings = aliases.load_map(map_path, valid_aliases)
    revision = review.mapping_revision(mappings)
    review.load_approval_store(approval_path)
    reader = content.Reader(token, opener, include_ideas=False)
    cards = reader.content_cards()
    observed = _utc(clock)
    if content.contains(cards, token):
        raise review.ReviewError("Source failed credential safety check")

    reviewed = [
        content.review_item("todo_card", card["id"], card, map_path, approval_path,
                            valid_aliases, None, revision)
        for card in cards
    ]
    if review.mapping_revision(aliases.load_map(map_path, valid_aliases)) != revision:
        raise review.ReviewError("Alias map changed during collection")
    if content.contains(reviewed, token):
        raise review.ReviewError("Output failed credential safety check")
    inventory = {
        "schema_version": 1,
        "status": ("complete" if all(item["review_status"] == "approved" for item in reviewed)
                   else "partial_review_pending"),
        "to_do_scope": "open",
        "cards": reviewed,
        "ideas": cached["ideas"],
        "ideas_status": cached["ideas_status"],
    }
    return inventory, {"status": "refreshed", "observed_at": observed.isoformat()}


def refresh_or_saved(cached, token, opener, map_path, approval_path, valid_aliases, *,
                     clock=lambda: dt.datetime.now(dt.timezone.utc)):
    """Keep the saved inventory on read failure and report a fixed safe reason."""
    try:
        return refresh_todo(cached, token, opener, map_path, approval_path, valid_aliases, clock=clock)
    except dry.ImportErrorSafe as error:
        if error.reason == "authentication":
            status = "auth_expired"
        elif error.reason in {"connection", "http-status"}:
            status = "source_unavailable"
        else:
            status = "invalid_source"
    except (aliases.AliasMapError, review.ReviewError, OSError, UnicodeError, ValueError, KeyError):
        status = "configuration_error"
    return cached, {"status": status, "observed_at": None}
