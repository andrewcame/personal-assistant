#!/usr/bin/env python3
"""Project reviewed Notion inventory into the private Overview boundary."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re

import notion_content_import
import notion_local_review
import notion_timed_ideas
import overview_private


def _time(value):
    if not isinstance(value, str):
        raise ValueError("Invalid observation time")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Invalid observation time") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Invalid observation time")
    return parsed


def _bind(envelope, pointer, bindings, used):
    overview_private.validate_text(envelope)
    if envelope["status"] == "available":
        digest = hashlib.sha256(envelope["text"].encode("utf-8")).hexdigest()
        if bindings.get(pointer) != digest:
            raise ValueError("Missing or invalid independent text binding")
        used.add(pointer)


def _bind_local(model, bindings, used):
    if model["plan"]["status"] == "available":
        for i, record in enumerate(model["plan"]["items"]):
            _bind(record["title"], f"/plan/items/{i}/title", bindings, used)
            for j, step in enumerate(record["steps"] or []):
                _bind(step["description"], f"/plan/items/{i}/steps/{j}/description", bindings, used)
    for section, field in (("upcoming", "text"), ("signals", "title")):
        if model[section]["status"] == "available":
            for i, item in enumerate(model[section]["items"]):
                _bind(item[field], f"/{section}/items/{i}/{field}", bindings, used)


def todo_policy(v2, inventory, approval_store, mapping_revision, local_bindings):
    """Bind task titles only after validating their existing per-item approvals.

    The caller must independently obtain the approval store and mapping revision
    through the protected local boundary, and provide trusted local bindings.
    No input in the inventory itself is evidence of approval or freshness.
    """
    overview_private.validate(v2)
    notion_local_review.validate_store(approval_store)
    if not isinstance(mapping_revision, str) or not re.fullmatch(r"[0-9a-f]{64}", mapping_revision):
        raise ValueError("Invalid mapping revision")
    if not isinstance(local_bindings, dict):
        raise ValueError("Invalid local bindings")
    used = set()
    _bind_local(v2, local_bindings, used)
    if used != set(local_bindings):
        raise ValueError("Unused local binding")
    if (not isinstance(inventory, dict) or type(inventory.get("schema_version")) is not int
            or inventory.get("schema_version") != 1 or inventory.get("to_do_scope") != "open"
            or not isinstance(inventory.get("cards"), list) or len(inventory["cards"]) > 200):
        raise ValueError("Invalid reviewed inventory")
    approvals = {(entry["kind"], entry["item_id"]): entry for entry in approval_store["approvals"]}
    bindings = dict(local_bindings)
    seen = set()
    for index, card in enumerate(inventory["cards"]):
        if not isinstance(card, dict) or card.get("review_status") not in {"approved", "pending", "ambiguous"}:
            raise ValueError("Invalid reviewed card")
        try:
            _, item_id = notion_local_review.identity("todo_card", card.get("id"))
        except notion_local_review.ReviewError:
            raise ValueError("Invalid reviewed card") from None
        if item_id != card["id"] or item_id in seen:
            raise ValueError("Invalid reviewed card")
        seen.add(item_id)
        content = card.get("content")
        if card["review_status"] != "approved":
            if content is not None:
                raise ValueError("Unreviewed card contains text")
            continue
        entry = approvals.get(("todo_card", item_id))
        if (not isinstance(content, dict) or entry is None or entry["mapping_revision"] != mapping_revision
                or entry["sanitized_hash"] != notion_local_review.digest(notion_content_import.encoded(content))):
            raise ValueError("Card approval does not match")
        title = {"status": "available", "text": content.get("title")}
        overview_private.validate_text(title)
        bindings[f"/notion/todo/items/{index}/title"] = hashlib.sha256(
            title["text"].encode("utf-8")).hexdigest()
    return {"input_mode": "reviewed-private-v3", "text_sha256": bindings,
            "url_sha256": {}, "ideas_bulk_approval": None}


def project_local_snapshot(v2, inventory, approval_store, mapping_revision, local_bindings):
    """Project exact locally approved cached titles without asserting source freshness.

    Unlike ``project``, this is not evidence of a Notion read and accepts no
    observation timestamp. Ideas are included only when every cached group
    still matches its explicit bulk attestation and the current mapping.
    """
    overview_private.validate(v2)
    notion_local_review.validate_store(approval_store)
    if not isinstance(mapping_revision, str) or not re.fullmatch(r"[0-9a-f]{64}", mapping_revision):
        raise ValueError("Invalid mapping revision")
    if not isinstance(local_bindings, dict):
        raise ValueError("Invalid local bindings")
    if (not isinstance(inventory, dict)
            or set(inventory) != {"schema_version", "status", "to_do_scope", "cards", "ideas",
                                 "ideas_status"}
            or type(inventory["schema_version"]) is not int or inventory["schema_version"] != 1
            or inventory["status"] not in {"complete", "partial_review_pending"}
            or inventory["to_do_scope"] != "open"
            or inventory["ideas_status"] not in {"read", "not_read_deferred"}
            or not isinstance(inventory["cards"], list) or len(inventory["cards"]) > 200
            or not isinstance(inventory["ideas"], list) or len(inventory["ideas"]) > 200):
        raise ValueError("Invalid saved inventory")

    approvals = {(entry["kind"], entry["item_id"]): entry
                 for entry in approval_store["approvals"]}
    used = set()
    _bind_local(v2, local_bindings, used)
    bindings = dict(local_bindings)
    todo_items, seen_todo = [], set()

    def reviewed_title(item, kind, field, attestation, seen):
        if (not isinstance(item, dict) or item.get("review_status") not in
                {"approved", "pending", "ambiguous"}):
            raise ValueError("Invalid saved review item")
        try:
            _, item_id = notion_local_review.identity(kind, item.get("id"))
        except notion_local_review.ReviewError:
            raise ValueError("Invalid saved review item") from None
        if item_id != item["id"] or item_id in seen:
            raise ValueError("Invalid saved review item")
        seen.add(item_id)
        content = item.get("content")
        if item["review_status"] != "approved":
            if content is not None:
                raise ValueError("Unreviewed saved item contains text")
            return None
        if not isinstance(content, dict):
            raise ValueError("Invalid approved saved item")
        approval = approvals.get((kind, item_id))
        if (approval is None or approval["mapping_revision"] != mapping_revision
                or approval["attestation"] != attestation
                or approval["sanitized_hash"] != notion_local_review.digest(
                    notion_content_import.encoded(content))):
            return None
        envelope = {"status": "available", "text": content.get(field)}
        try:
            overview_private.validate_text(envelope)
        except ValueError:
            return None
        return envelope

    for card in inventory["cards"]:
        title = reviewed_title(card, "todo_card", "title",
                               notion_local_review.ATTESTATION, seen_todo)
        if title is None:
            continue
        index = len(todo_items)
        pointer = f"/notion/todo/items/{index}/title"
        bindings[pointer] = hashlib.sha256(title["text"].encode("utf-8")).hexdigest()
        todo_items.append({"selection": "open", "title": title})

    ideas_items, seen_ideas = [], set()
    ideas_available = inventory["ideas_status"] == "read"
    if ideas_available:
        for group in inventory["ideas"]:
            title = reviewed_title(group, "idea_group", "text",
                                   notion_local_review.BULK_ATTESTATION, seen_ideas)
            if title is None:
                continue
            index = len(ideas_items)
            pointer = f"/notion/ideas/items/{index}/title"
            bindings[pointer] = hashlib.sha256(title["text"].encode("utf-8")).hexdigest()
            ideas_items.append({"title": title})
    if not ideas_available or not ideas_items:
        ideas = {"status": "deferred", "observed_at": None, "freshness": "unknown", "items": None}
        for pointer in list(bindings):
            if pointer.startswith("/notion/ideas/"):
                del bindings[pointer]
    else:
        ideas = {"status": "partial", "observed_at": None, "freshness": "unknown",
                 "items": ideas_items}

    if set(local_bindings) != used:
        raise ValueError("Unused local binding")
    used.update(pointer for pointer in bindings if pointer.startswith("/notion/"))
    if set(bindings) != used:
        raise ValueError("Unused independent binding")
    result = dict(v2)
    result["schema_version"] = 4
    result["notion"] = {
        "schema_version": "reviewed-notion-snapshot-1",
        "todo": {"status": "partial", "observed_at": None, "freshness": "unknown",
                 "items": todo_items},
        "ideas": ideas,
    }
    if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode("utf-8")) > overview_private.MAX_OUTPUT_BYTES:
        raise ValueError("Private Overview exceeds size limit")
    policy = {"input_mode": "reviewed-private-snapshot-v4", "text_sha256": bindings}
    return result, policy


def project(v2, inventory, observation, policy):
    """Build v3 from independent policy and independently supplied observation evidence.

    This function does not publish or authenticate any input. The caller must
    obtain observation and policy from its trusted local execution boundary.
    """
    overview_private.validate(v2)
    if (not isinstance(policy, dict)
            or set(policy) != {"input_mode", "text_sha256", "url_sha256", "ideas_bulk_approval"}
            or policy["input_mode"] != "reviewed-private-v3"
            or not isinstance(policy["text_sha256"], dict)
            or len(policy["text_sha256"]) > 20000
            or policy["url_sha256"] != {} or policy["ideas_bulk_approval"] is not None):
        raise ValueError("Invalid independent policy")
    pointer_pattern = re.compile(
        r"/(?:plan/items/[0-9]+/(?:title|steps/[0-9]+/description)"
        r"|upcoming/items/[0-9]+/text|signals/items/[0-9]+/title|notion/todo/items/[0-9]+/title)")
    for pointer, digest in policy["text_sha256"].items():
        if (not isinstance(pointer, str) or not pointer_pattern.fullmatch(pointer)
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Invalid independent text binding")
    if not isinstance(observation, dict) or set(observation) != {"status", "attempted_at", "observed_at", "freshness"}:
        raise ValueError("Invalid observation evidence")
    status = observation["status"]
    attempted, observed, freshness = (observation[key] for key in ("attempted_at", "observed_at", "freshness"))
    if status in {"unavailable", "not_read", "deferred"}:
        if (attempted, observed, freshness, inventory) != (None, None, "missing", None):
            raise ValueError("Invalid unavailable observation")
    elif status in {"available", "partial", "failed"}:
        if _time(attempted) > _time(v2["generated_at"]):
            raise ValueError("Invalid observation evidence")
        if observed is None:
            if status != "failed" or freshness != "missing" or inventory is not None:
                raise ValueError("Invalid missing observation")
        elif _time(observed) > _time(attempted) or freshness not in {"unknown", "stale"}:
            raise ValueError("Invalid observation evidence")
    else:
        raise ValueError("Invalid observation status")
    if observed is not None and (not isinstance(inventory, dict) or type(inventory.get("schema_version")) is not int
            or inventory.get("schema_version") != 1
            or inventory.get("to_do_scope") != "open"
            or inventory.get("status") not in {"complete", "partial_review_pending"}
            or not isinstance(inventory.get("cards"), list) or len(inventory["cards"]) > 200):
        raise ValueError("Invalid reviewed inventory")
    items, used = [], set()
    _bind_local(v2, policy["text_sha256"], used)
    for card in inventory["cards"] if observed is not None else ():
        if not isinstance(card, dict) or card.get("review_status") not in {"approved", "pending", "ambiguous"}:
            raise ValueError("Invalid reviewed card")
        card_status, content = card["review_status"], card.get("content")
        if card_status == "approved":
            if not isinstance(content, dict):
                raise ValueError("Invalid reviewed card")
            title = {"status": "available", "text": content.get("title")}
            key = f"/notion/todo/items/{len(items)}/title"
            _bind(title, key, policy["text_sha256"], used)
        else:
            if content is not None:
                raise ValueError("Unreviewed card contains text")
            title = {"status": "pending", "text": None}
        items.append({"selection": "open", "title": title, "url": None})
    if set(policy["text_sha256"]) != used:
        raise ValueError("Unused independent text binding")
    if status == "available" and (inventory["status"] != "complete"
                                  or any(item["title"]["status"] != "available" for item in items)):
        status = "partial"
    todo = {"status": status, "attempted_at": attempted, "observed_at": observed,
            "freshness": freshness, "items": items if observed is not None else None}
    ideas = {"status": "deferred", "attempted_at": None, "observed_at": None,
             "freshness": "missing", "items": None}
    result = dict(v2)
    result["schema_version"] = 3
    result["notion"] = {"schema_version": "reviewed-notion-1", "todo": todo, "ideas": ideas}
    if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode("utf-8")) > overview_private.MAX_OUTPUT_BYTES:
        raise ValueError("Private Overview exceeds size limit")
    return result


def project_with_current_ideas(v2, inventory, observation, todo_policy, roots, mappings,
                               confirmation, ideas_observed_at, ideas_attempted_at, now):
    """Project separately confirmed Ideas after verifying a second source read.

    The caller must independently obtain all arguments through its trusted
    execution boundary. This does not read or publish any files.
    """
    result = project(v2, inventory, observation, todo_policy)
    generated_at = _time(v2["generated_at"])
    section, idea_bindings, grant = notion_timed_ideas.verify_current(
        roots, mappings, confirmation, ideas_observed_at, ideas_attempted_at, generated_at, now)
    bindings = dict(todo_policy["text_sha256"])
    if set(bindings).intersection(idea_bindings):
        raise ValueError("Overlapping independent bindings")
    bindings.update(idea_bindings)
    if len(bindings) > overview_private.MAX_APPROVALS:
        raise ValueError("Too many independent bindings")
    policy = {"input_mode": "reviewed-private-v3", "text_sha256": bindings,
              "url_sha256": {}, "ideas_bulk_approval": grant}
    result["notion"]["ideas"] = section
    if len(json.dumps(result, ensure_ascii=True, allow_nan=False).encode("utf-8")) > overview_private.MAX_OUTPUT_BYTES:
        raise ValueError("Private Overview exceeds size limit")
    return result, policy
