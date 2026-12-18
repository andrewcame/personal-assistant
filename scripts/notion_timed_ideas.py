#!/usr/bin/env python3
"""Timed local Ideas consent and read-only verification; persistence is caller-supplied."""
from __future__ import annotations

import datetime as dt
import hashlib

import notion_content_import as content
import notion_local_review as review
import overview_private


def _utc(value):
    if not isinstance(value, dt.datetime) or value.utcoffset() != dt.timedelta(0):
        raise review.ReviewError("Invalid approval time")
    return value


def read_consent(console_in, console_out, now):
    console_out.write(
        "Ideas will be read locally, including their text. This grants read "
        "permission for 90 days; a separate confirmation is required to export "
        "the reviewed items. Type READ IDEAS to grant; anything else cancels: "
    )
    console_out.flush()
    if review._read_line(console_in) != "READ IDEAS":
        return None
    approved_at = _utc(now())
    return {"approved_at": approved_at.isoformat(),
            "expires_at": (approved_at + dt.timedelta(days=90)).isoformat()}


def two_read_current(token, opener, load_mappings, persist_grant, persist_confirmation,
                     console_in, console_out, now, prior_grant=None, prior_confirmation=None,
                     on_stage=None):
    """Orchestrate two reads around explicit consent and durable attestations.

    Persistence callbacks are supplied by the trusted local boundary and must
    fail if they cannot durably protect the entire record. This function does
    not itself provide that boundary or publish an inventory.
    """
    if not isinstance(token, str) or not token.strip():
        raise review.ReviewError("Private local configuration is incomplete")
    set_stage = on_stage or (lambda _stage: None)
    grant = None
    if prior_grant is not None or prior_confirmation is not None:
        if (not isinstance(prior_grant, dict) or set(prior_grant) != {"approved_at", "expires_at"}
                or not isinstance(prior_confirmation, dict)
                or prior_confirmation.get("read_grant") != prior_grant):
            raise review.ReviewError("Invalid previous Ideas approval")
        try:
            start = _utc(dt.datetime.fromisoformat(prior_grant["approved_at"]))
            end = _utc(dt.datetime.fromisoformat(prior_grant["expires_at"]))
        except (ValueError, TypeError):
            raise review.ReviewError("Invalid previous Ideas approval") from None
        current = _utc(now())
        if end - start != dt.timedelta(days=90) or current < start:
            raise review.ReviewError("Invalid previous Ideas approval")
        if current <= end:
            grant = prior_grant
    if grant is None:
        set_stage("ideas-consent")
        prior_confirmation = None
        grant = read_consent(console_in, console_out, now)
        if grant is None:
            raise review.ReviewError("Ideas read not approved")
    set_stage("commit")
    persist_grant(grant)
    set_stage("map")
    mappings = load_mappings()
    revision = review.mapping_revision(mappings)

    def read():
        set_stage("ideas-fetch")
        reader = content.Reader(token, opener, include_ideas=True)
        reader.on_stage = set_stage
        roots = reader.blocks(content.PAGES["Ideas"])
        if content.contains(roots, token):
            raise review.ReviewError("Source failed credential safety check")
        observed = _utc(now())
        if review.mapping_revision(load_mappings()) != revision:
            raise review.ReviewError("Alias map changed during collection")
        return roots, observed

    roots, observed = read()
    set_stage("ideas-review")
    confirmation = None
    if prior_confirmation is not None:
        try:
            verify_current(roots, mappings, prior_confirmation, observed, observed, observed, observed)
        except review.ReviewError:
            pass  # Changed items require a fresh, explicit local attestation.
        else:
            confirmation = prior_confirmation
    if confirmation is None:
        confirmation = confirm_current(roots, mappings, grant, observed, console_in, console_out, now)
    if confirmation is None:
        raise review.ReviewError("Ideas not approved for export")
    if review.mapping_revision(load_mappings()) != revision:
        raise review.ReviewError("Alias map changed during review")
    set_stage("commit")
    persist_confirmation(confirmation)
    set_stage("ideas-verify")
    roots, observed = read()
    attempted = _utc(now())
    verify_current(roots, mappings, confirmation, observed, attempted, attempted, attempted)
    return roots, mappings, confirmation, observed, attempted


def _prepare(roots, mappings, store):
    if store is not None:
        review.validate_store(store)
    if not isinstance(roots, list):
        raise review.ReviewError("Invalid Ideas collection")
    approved = ({(row["kind"], row["item_id"]): row for row in store["approvals"]}
                if store is not None else None)
    revision = review.mapping_revision(mappings)
    records, proposals, seen = [], [], set()
    for root in roots:
        if not isinstance(root, dict) or "id" not in root:
            raise review.ReviewError("Invalid Ideas collection")
        sanitized = content.transform(root, mappings)
        record = content.record_for("idea_group", root["id"], root, sanitized, mappings)
        if record["item_id"] in seen:
            raise review.ReviewError("Duplicate Ideas item")
        seen.add(record["item_id"])
        if approved is not None:
            prior = approved.get(("idea_group", record["item_id"]))
            if prior is None or any(prior[key] != value for key, value in record.items()):
                raise review.ReviewError("Ideas changed or require review")
        records.append(record)
        proposals.append(sanitized)
    return revision, records, proposals


def prepare(roots, mappings, store):
    """Require every current source/proposal to match an existing attestation."""
    if store is None:
        raise review.ReviewError("Invalid approval file")
    return _prepare(roots, mappings, store)


def prepare_current(roots, mappings):
    """Prepare current items for an explicit new bulk attestation."""
    return _prepare(roots, mappings, None)


def confirm(roots, mappings, store, grant, observed_at, console_in, console_out, now):
    """Confirm previously approved exact items separately from read consent."""
    if store is None:
        raise review.ReviewError("Invalid approval file")
    return _confirm(roots, mappings, store, grant, observed_at, console_in, console_out, now)


def confirm_current(roots, mappings, grant, observed_at, console_in, console_out, now):
    """Explicitly review all current proposals, including new and changed items."""
    return _confirm(roots, mappings, None, grant, observed_at, console_in, console_out, now)


def _confirm(roots, mappings, store, grant, observed_at, console_in, console_out, now):
    if not isinstance(grant, dict) or set(grant) != {"approved_at", "expires_at"}:
        raise review.ReviewError("Invalid Ideas read grant")
    try:
        start = _utc(dt.datetime.fromisoformat(grant["approved_at"]))
        end = _utc(dt.datetime.fromisoformat(grant["expires_at"]))
    except (ValueError, TypeError):
        raise review.ReviewError("Invalid Ideas read grant") from None
    observed_at = _utc(observed_at)
    if end - start != dt.timedelta(days=90) or not start <= observed_at <= _utc(now()) <= end:
        raise review.ReviewError("Ideas observation outside read grant")
    revision, records, proposals = _prepare(roots, mappings, store)
    console_out.write("Current Ideas proposals (local only):\n")
    for proposal in proposals:
        console_out.write("\n" + content.display(proposal) + "\n")
    console_out.write(
        "\nConfirm all current Ideas and displayed proposals are safe to save, "
        "with no real names, prohibited people-process details or other sensitive material. "
        "Unknown names are not detected. This is a bulk attestation, not individual review. "
        "Type APPROVE CURRENT IDEAS to approve these exact items; "
        "anything else cancels: "
    )
    console_out.flush()
    if review._read_line(console_in) != "APPROVE CURRENT IDEAS":
        return None
    confirmed_at = _utc(now())
    if not observed_at <= confirmed_at <= end:
        raise review.ReviewError("Ideas confirmation outside read grant")
    return {
        "method": "local_console_ideas_renewal", "confirmed_at": confirmed_at.isoformat(),
        "read_grant": dict(grant), "observed_at": observed_at.isoformat(),
        "mapping_revision": revision, "records": records,
    }


def verify_after_confirmation(roots, mappings, store, confirmation, observed_at, attempted_at, generated_at, now):
    """Project a second read only when it exactly matches the confirmed items.

    All arguments must come from the trusted local execution boundary; this
    in-memory function neither reads Notion nor persists an approval.
    """
    if store is None:
        raise review.ReviewError("Invalid approval file")
    return _verify(roots, mappings, store, confirmation, observed_at, attempted_at, generated_at, now)


def verify_current(roots, mappings, confirmation, observed_at, attempted_at, generated_at, now):
    """Project a second read against the exact newly confirmed current items."""
    return _verify(roots, mappings, None, confirmation, observed_at, attempted_at, generated_at, now)


def _verify(roots, mappings, store, confirmation, observed_at, attempted_at, generated_at, now):
    if (not isinstance(confirmation, dict) or set(confirmation) != {
            "method", "confirmed_at", "read_grant", "observed_at", "mapping_revision", "records"
    } or confirmation["method"] != "local_console_ideas_renewal"):
        raise review.ReviewError("Invalid Ideas confirmation")
    grant = confirmation["read_grant"]
    if not isinstance(grant, dict) or set(grant) != {"approved_at", "expires_at"}:
        raise review.ReviewError("Invalid Ideas read grant")
    try:
        start = _utc(dt.datetime.fromisoformat(grant["approved_at"]))
        end = _utc(dt.datetime.fromisoformat(grant["expires_at"]))
        confirmed = _utc(dt.datetime.fromisoformat(confirmation["confirmed_at"]))
        initial_observation = _utc(dt.datetime.fromisoformat(confirmation["observed_at"]))
    except (ValueError, TypeError):
        raise review.ReviewError("Invalid Ideas confirmation") from None
    observed_at, attempted_at, generated_at, now = map(_utc, (observed_at, attempted_at, generated_at, now))
    if (end - start != dt.timedelta(days=90)
            or not start <= initial_observation <= confirmed <= observed_at <= attempted_at <= generated_at <= now <= end):
        raise review.ReviewError("Ideas verification outside read grant")
    revision, records, proposals = _prepare(roots, mappings, store)
    if (revision != confirmation["mapping_revision"] or not isinstance(confirmation["records"], list)
            or any(not isinstance(record, dict) or not isinstance(record.get("item_id"), str)
                   for record in confirmation["records"])
            or sorted(records, key=lambda record: record["item_id"])
            != sorted(confirmation["records"], key=lambda record: record["item_id"])):
        raise review.ReviewError("Ideas changed since confirmation")
    if len(proposals) > 200:
        raise review.ReviewError("Too many Ideas items")
    items, bindings = [], {}
    for index, proposal in enumerate(proposals):
        title = {"status": "available", "text": proposal.get("text")}
        try:
            overview_private.validate_text(title)
        except ValueError:
            title = {"status": "unavailable", "text": None}
        if title["status"] == "available":
            bindings[f"/notion/ideas/items/{index}/title"] = hashlib.sha256(
                title["text"].encode("utf-8")).hexdigest()
        items.append({"title": title, "url": None})
    part = {"status": "available" if all(item["title"]["status"] == "available" for item in items) else "partial",
            "attempted_at": attempted_at.isoformat(), "observed_at": observed_at.isoformat(),
            "freshness": "unknown", "items": items}
    return part, bindings, dict(grant)
