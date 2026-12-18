#!/usr/bin/env python3
"""Read approved Notion sources into a review-gated local inventory."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener

import notion_alias_map as aliases
import notion_dry_run as dry
import notion_local_review as review
from notion_probe import NoRedirect, PAGES, TODO_SOURCE


OUTPUT = dry.ROOT / "reports" / "notion-reviewed-import.json"
FIELDS = ("Name", "Status", "Priority", "Due date", "Record")
SOURCE_PATH = f"/data_sources/{TODO_SOURCE}"
TEXT_TYPES = {"paragraph", "bulleted_list_item", "numbered_list_item", "to_do",
              "heading_1", "heading_2", "heading_3", "heading_4", "toggle", "quote", "callout"}
MAX_DEPTH = 50


def safe_text(value):
    if (not isinstance(value, str) or len(value) > review.MAX_TEXT
            or any(unicodedata.category(char).startswith("C") and char not in "\r\n\t" for char in value)):
        raise dry.ImportErrorSafe("Invalid source text")
    return value


def rich_text(value, *, title=False):
    if not isinstance(value, list) or (title and len(value) >= 25):
        raise dry.ImportErrorSafe("Missing or potentially incomplete rich text")
    parts = []
    for item in value:
        if not isinstance(item, dict):
            raise dry.ImportErrorSafe("Invalid rich text")
        parts.append(safe_text(item.get("plain_text")))
    return safe_text("".join(parts))


def option_name(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise dry.ImportErrorSafe("Invalid source option")
    dry.option_id(value)
    return safe_text(value.get("name"))


def edited_time(value):
    if not isinstance(value, str) or not value.endswith("Z") or len(value) > 40:
        raise dry.ImportErrorSafe("Missing or invalid source timestamp")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise dry.ImportErrorSafe("Missing or invalid source timestamp") from None
    if parsed.tzinfo is None:
        raise dry.ImportErrorSafe("Missing or invalid source timestamp")
    return value


def card_data(page):
    # Validate identity and exact expected types without retaining unchecked fields.
    if not isinstance(page, dict) or page.get("object") != "page":
        raise dry.ImportErrorSafe("Invalid To Do page")
    parent = page.get("parent")
    if (not isinstance(parent, dict) or parent.get("type") != "data_source_id"
            or dry.safe_id(parent.get("data_source_id"), "data source") != TODO_SOURCE):
        raise dry.ImportErrorSafe("Unexpected To Do source")
    props = page.get("properties")
    if not isinstance(props, dict) or set(props) != set(FIELDS):
        raise dry.ImportErrorSafe("Missing or unexpected To Do properties")
    for name, kind in (("Name", "title"), ("Status", "status"), ("Priority", "select"),
                       ("Due date", "date"), ("Record", "multi_select")):
        prop = props[name]
        if not isinstance(prop, dict) or prop.get("type") != kind or kind not in prop:
            raise dry.ImportErrorSafe("Invalid To Do property")
    tags = props["Record"]["multi_select"]
    if not isinstance(tags, list):
        raise dry.ImportErrorSafe("Invalid Record tags")
    tags = sorted(option_name(tag) for tag in tags if tag is not None)
    if len(tags) != len(props["Record"]["multi_select"]) or len(set(tags)) != len(tags):
        raise dry.ImportErrorSafe("Invalid Record tags")
    due = props["Due date"]["date"]
    if due is not None:
        if not isinstance(due, dict) or not isinstance(due.get("start"), str):
            raise dry.ImportErrorSafe("Invalid due date")
        due = {key: safe_text(due.get(key)) if due.get(key) is not None else None
               for key in ("start", "end", "time_zone")}
    more = props["Name"].get("has_more")
    if more is not None and (type(more) is not bool or more):
        raise dry.ImportErrorSafe("Missing or potentially incomplete rich text")
    return {
        "id": dry.safe_id(page.get("id"), "page"),
        "edited": edited_time(page.get("last_edited_time")),
        "title": rich_text(props["Name"]["title"], title=True),
        "status": option_name(props["Status"]["status"]),
        "priority": option_name(props["Priority"]["select"]),
        "due": due,
        "records": tags,
    }


def status_options(data):
    """Classify option IDs using Notion's status groups, not option labels."""
    if (data.get("object") != "data_source"
            or dry.safe_id(data.get("id"), "data source") != TODO_SOURCE):
        raise dry.ImportErrorSafe("Unexpected status metadata source")
    properties = data.get("properties")
    prop = properties.get("Status") if isinstance(properties, dict) else None
    settings = prop.get("status") if isinstance(prop, dict) and prop.get("type") == "status" else None
    if not isinstance(settings, dict) or not isinstance(settings.get("options"), list):
        raise dry.ImportErrorSafe("Status classification unavailable")
    options = {}
    for option in settings["options"]:
        identifier = dry.option_id(option)
        if identifier is None or identifier in options:
            raise dry.ImportErrorSafe("Ambiguous status options")
        options[identifier] = safe_text(option.get("name"))
    groups = settings.get("groups")
    if not isinstance(groups, list) or len(groups) != 3:
        raise dry.ImportErrorSafe("Status classification unavailable")
    classified, names = {}, set()
    for group in groups:
        if not isinstance(group, dict):
            raise dry.ImportErrorSafe("Invalid status group")
        name, identifiers = group.get("name"), group.get("option_ids")
        if (not isinstance(name, str) or name not in {"To-do", "In progress", "Complete"}
                or name in names or not isinstance(identifiers, list)):
            raise dry.ImportErrorSafe("Status classification unavailable or ambiguous")
        names.add(name)
        for identifier in identifiers:
            if not isinstance(identifier, str) or identifier not in options or identifier in classified:
                raise dry.ImportErrorSafe("Ambiguous status classification")
            classified[identifier] = name != "Complete"
    if set(classified) != set(options):
        raise dry.ImportErrorSafe("Status classification incomplete")
    return options, classified


class Reader(dry.Reader):
    def __init__(self, token, opener, include_ideas=False, on_stage=None):
        super().__init__(token, opener)
        self.on_stage = on_stage or (lambda _stage: None)
        self.allowed_blocks = {PAGES["Ideas"]} if include_ideas else set()
        self.ideas_blocks = {PAGES["Ideas"]} if include_ideas else set()
        self.seen_blocks = set(self.allowed_blocks)
        self.status_filter = None

    def request(self, method, path, cursor=None):
        if cursor is not None and (not isinstance(cursor, str) or not cursor or len(cursor) > 1024):
            raise dry.ImportErrorSafe("Invalid pagination cursor")
        if method == "POST" and path == dry.TODO_PATH:
            if self.status_filter is None:
                raise dry.ImportErrorSafe("Status classification unavailable")
            query = [("filter_properties", name) for name in FIELDS]
            body = {"page_size": 100, "result_type": "page", "filter": self.status_filter}
            if cursor is not None:
                body["start_cursor"] = cursor
            return self._fetch(method, path, query, json.dumps(body).encode("utf-8"))
        if method == "GET" and path == SOURCE_PATH and cursor is None:
            return self._fetch(method, path, [], None)
        if method == "GET" and path in {
            f"/blocks/{block_id}/children" for block_id in self.allowed_blocks
        }:
            query = [("page_size", "100")]
            if cursor is not None:
                query.append(("start_cursor", cursor))
            return self._fetch(method, path, query, None)
        raise dry.ImportErrorSafe("Requested endpoint is outside the approved scope")

    def content_cards(self):
        self.on_stage("todo-schema")
        options, classified = status_options(self.request("GET", SOURCE_PATH))
        open_names = [options[key] for key in sorted(options) if classified[key]]
        if not open_names or len(set(options.values())) != len(options):
            raise dry.ImportErrorSafe("Open status classification unavailable or ambiguous")
        self.status_filter = {"or": [{"property": "Status", "status": {"equals": name}} for name in open_names]}
        self.on_stage("todo-fetch")
        cards, seen = [], set()
        for page in self.pages("POST", dry.TODO_PATH):
            if not isinstance(page, dict) or not isinstance(page.get("properties"), dict):
                raise dry.ImportErrorSafe("Invalid To Do page")
            metadata = dry.card_metadata({**page, "properties": {
                key: value for key, value in page["properties"].items() if key in dry.PROPERTIES
            }})
            if metadata["id"] in seen:
                raise dry.ImportErrorSafe("Duplicate To Do page")
            seen.add(metadata["id"])
            status_id = metadata["status_option_id"]
            if status_id not in classified:
                raise dry.ImportErrorSafe("Card status classification unavailable")
            if classified[status_id]:
                cards.append(card_data(page))
        if len({card["id"] for card in cards}) != len(cards):
            raise dry.ImportErrorSafe("Duplicate To Do page")
        for card in cards:
            if any(tag in ("BLOCKED", "WAITING") for tag in card["records"]):
                self.allowed_blocks.add(card["id"])
        return sorted(cards, key=lambda card: card["id"])

    def blocks(self, parent_id, depth=0):
        self.on_stage("ideas-fetch" if parent_id in self.ideas_blocks else "todo-fetch")
        if depth > MAX_DEPTH:
            raise dry.ImportErrorSafe("Source nesting limit exceeded")
        result = []
        for block in self.pages("GET", f"/blocks/{parent_id}/children"):
            if not isinstance(block, dict) or block.get("object") != "block":
                raise dry.ImportErrorSafe("Invalid source block")
            parent = block.get("parent")
            expected = "page_id" if depth == 0 else "block_id"
            if (not isinstance(parent, dict) or parent.get("type") != expected
                    or dry.safe_id(parent.get(expected), "parent") != parent_id):
                raise dry.ImportErrorSafe("Unexpected source block parent")
            block_id = dry.safe_id(block.get("id"), "block")
            if block_id in self.seen_blocks or len(self.seen_blocks) >= dry.MAX_ITEMS:
                raise dry.ImportErrorSafe("Duplicate or excessive source blocks")
            kind = block.get("type")
            if not isinstance(kind, str) or kind not in TEXT_TYPES or type(block.get("has_children")) is not bool:
                raise dry.ImportErrorSafe("Unsupported source block")
            details = block.get(kind)
            if not isinstance(details, dict):
                raise dry.ImportErrorSafe("Invalid source block")
            node = {"id": block_id, "type": kind, "edited": edited_time(block.get("last_edited_time")),
                    "text": rich_text(details.get("rich_text")), "children": []}
            if kind == "to_do":
                if type(details.get("checked")) is not bool:
                    raise dry.ImportErrorSafe("Invalid source checkbox")
                node["checked"] = details["checked"]
            self.seen_blocks.add(block_id)
            if block["has_children"]:
                self.allowed_blocks.add(block_id)
                if parent_id in self.ideas_blocks:
                    self.ideas_blocks.add(block_id)
                node["children"] = self.blocks(block_id, depth + 1)
            result.append(node)
        return result


def transform(value, mappings, key=None):
    if isinstance(value, dict):
        return {name: transform(item, mappings, name) for name, item in value.items()}
    if isinstance(value, list):
        return [transform(item, mappings, key) for item in value]
    if isinstance(value, str) and key in {"title", "status", "priority", "records", "text"}:
        if key == "records" and value in {"IN PROGRESS", "BLOCKED", "WAITING"}:
            return value
        result = aliases.suggest(value, mappings)
        if result["status"] != "proposed":
            raise review.ReviewError("Ambiguous alias match")
        return result["text"]
    return value


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def record_for(kind, item_id, source, sanitized, mappings):
    kind, item_id = review.identity(kind, item_id)
    return {"kind": kind, "item_id": item_id, "original_hash": review.digest(encoded(source)),
            "sanitized_hash": review.digest(encoded(sanitized)), "mapping_revision": review.mapping_revision(mappings)}


def display(value, depth=0):
    """Render multiline text without interpreting source text as console control."""
    indent = "  " * depth
    if isinstance(value, dict):
        return "\n".join(f"{indent}{key}:\n{display(item, depth + 1)}" for key, item in value.items())
    if isinstance(value, list):
        if not value:
            return indent + "(empty)"
        return "\n".join(f"{indent}-\n{display(item, depth + 1)}" for item in value)
    if isinstance(value, str):
        value = value.replace("\r", "\\r").replace("\t", "\\t")
        return "\n".join(indent + "| " + line for line in value.split("\n"))
    return indent + str(value)


def review_item(kind, item_id, source, map_path, approval_path, valid_aliases, interactive, expected_revision):
    mappings = aliases.load_map(map_path, valid_aliases)
    if review.mapping_revision(mappings) != expected_revision:
        raise review.ReviewError("Alias map changed during collection")
    try:
        sanitized = transform(source, mappings)
    except review.ReviewError:
        return {"id": item_id, "review_status": "ambiguous", "content": None}
    record = record_for(kind, item_id, source, sanitized, mappings)
    store = review.load_approval_store(approval_path)
    matched = any(all(entry[key] == value for key, value in record.items()) for entry in store["approvals"])
    if not matched and interactive is not None:
        console_in, console_out = interactive
        if review.prompt_review(console_in, console_out, display(source), display(sanitized)):
            if review.mapping_revision(aliases.load_map(map_path, valid_aliases)) != record["mapping_revision"]:
                raise review.ReviewError("Alias map changed during review")
            review._record_approval(approval_path, record)
            matched = True
    return {"id": item_id, "review_status": "approved" if matched else "pending",
            "content": sanitized if matched else None}


def contains(value, secret):
    if isinstance(value, str):
        return secret in value
    if isinstance(value, dict):
        return any(contains(key, secret) or contains(item, secret) for key, item in value.items())
    if isinstance(value, list):
        return any(contains(item, secret) for item in value)
    return False


def has_text(nodes):
    return any(node["text"].strip() or has_text(node["children"]) for node in nodes)


def bulk_review_ideas(roots, map_path, approval_path, valid_aliases, interactive, expected_revision):
    if interactive is None:
        raise review.ReviewError("A local interactive console is required for bulk approval")
    mappings = aliases.load_map(map_path, valid_aliases)
    if review.mapping_revision(mappings) != expected_revision:
        raise review.ReviewError("Alias map changed during collection")
    store = review.load_approval_store(approval_path)
    pending = []
    for root in roots:
        sanitized = transform(root, mappings)
        record = record_for("idea_group", root["id"], root, sanitized, mappings)
        if not any(all(entry[key] == value for key, value in record.items()) for entry in store["approvals"]):
            pending.append((record, root, sanitized))
    if not pending:
        return
    console_in, console_out = interactive
    console_out.write("Current unapproved Ideas, original and proposed (local only):\n")
    for _, original, sanitized in pending:
        console_out.write("\nOriginal:\n" + display(original) + "\nProposed:\n" + display(sanitized) + "\n")
    console_out.write(
        "\nConfirm you reviewed ALL current Ideas and each proposal is safe to save: "
        "no real names, prohibited people-process details or other sensitive material. "
        "Unknown names are not detected. This is a bulk attestation, not individual review. "
        "Type APPROVE CURRENT IDEAS to approve these exact items once; anything else leaves them pending: "
    )
    console_out.flush()
    if review._read_line(console_in) != "APPROVE CURRENT IDEAS":
        return
    if review.mapping_revision(aliases.load_map(map_path, valid_aliases)) != expected_revision:
        raise review.ReviewError("Alias map changed during review")
    review._record_approvals(approval_path, [record for record, _, _ in pending], review.BULK_ATTESTATION)


def collect(token, opener, map_path, approval_path, valid_aliases, interactive=None,
            include_ideas=False, bulk_ideas=False, review_cards=True, on_observed=None,
            on_stage=None):
    if bulk_ideas and (not include_ideas or interactive is None):
        raise review.ReviewError("Bulk Ideas approval requires an interactive Ideas read")
    try:
        if os.path.samefile(map_path, approval_path):
            raise review.ReviewError("Approval file must be separate")
    except OSError:
        raise review.ReviewError("Cannot verify private files") from None
    # Freeze the mapping revision for the entire snapshot.
    set_stage = on_stage or (lambda _stage: None)
    set_stage("map")
    start_revision = review.mapping_revision(aliases.load_map(map_path, valid_aliases))
    set_stage("approval")
    review.load_approval_store(approval_path)
    reader = Reader(token, opener, include_ideas=include_ideas, on_stage=set_stage)
    cards = reader.content_cards()
    if review_cards:
        set_stage("review")
    ideas = reader.blocks(PAGES["Ideas"]) if include_ideas else []
    descriptions = {}
    for card in cards:
        if any(tag in ("BLOCKED", "WAITING") for tag in card["records"]):
            descriptions[card["id"]] = reader.blocks(card["id"])
    if contains(cards, token) or contains(descriptions, token) or contains(ideas, token):
        raise review.ReviewError("Source failed credential safety check")
    if on_observed is not None:
        on_observed()
    result = {"schema_version": 1, "status": "complete", "cards": [],
              "ideas": [], "ideas_status": "read" if include_ideas else "not_read_deferred",
              "to_do_scope": "open"}
    card_console = interactive if review_cards else None
    for card in cards:
        entry = review_item("todo_card", card["id"], card, map_path, approval_path, valid_aliases,
                            card_console, start_revision)
        if card["id"] in descriptions:
            if has_text(descriptions[card["id"]]):
                entry["description"] = review_item("todo_description", card["id"], descriptions[card["id"]],
                                                   map_path, approval_path, valid_aliases, card_console, start_revision)
            else:
                entry["description"] = {"id": card["id"], "review_status": "missing", "content": None}
        else:
            entry["description"] = {"review_status": "not_requested", "content": None}
        result["cards"].append(entry)
    if bulk_ideas:
        set_stage("ideas-review")
        bulk_review_ideas(ideas, map_path, approval_path, valid_aliases, interactive, start_revision)
    for root in ideas:
        result["ideas"].append(review_item(
            "idea_group", root["id"], root, map_path, approval_path, valid_aliases,
            None if bulk_ideas else interactive, start_revision))
    if review.mapping_revision(aliases.load_map(map_path, valid_aliases)) != start_revision:
        raise review.ReviewError("Alias map changed during collection")
    all_items = result["cards"] + result["ideas"] + [
        item["description"] for item in result["cards"] if item["description"]["review_status"] != "not_requested"
    ]
    if any(item["review_status"] != "approved" for item in all_items):
        result["status"] = "partial_review_pending"
    if contains(result, token):
        raise review.ReviewError("Output failed credential safety check")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="Review pending items in a local console")
    parser.add_argument("--include-ideas", action="store_true", help="Read Ideas with the usual review gate")
    parser.add_argument("--approve-current-ideas", action="store_true",
                        help="Explicitly attest to the current Ideas together in a local console")
    args = parser.parse_args(argv)
    token = os.environ.get("NOTION_TOKEN", "")
    map_value, approval_value = os.environ.get("NOTION_ALIAS_MAP"), os.environ.get("NOTION_APPROVAL_FILE")
    if not token.strip() or not map_value or not approval_value:
        print("Private local configuration is incomplete; no requests were made.", file=sys.stderr)
        return 2
    try:
        map_path, approval_path = Path(map_value), Path(approval_value)
        valid_aliases = review.allowed_aliases()
        if args.review or args.approve_current_ideas:
            with open("CONIN$", "r", encoding="utf-8") as console_in, \
                    open("CONOUT$", "w", encoding="utf-8") as console_out:
                if not console_in.isatty() or not console_out.isatty():
                    raise review.ReviewError("A local interactive console is required")
                result = collect(token, build_opener(NoRedirect()), map_path, approval_path,
                                 valid_aliases, (console_in, console_out),
                                 include_ideas=args.include_ideas or args.approve_current_ideas,
                                 bulk_ideas=args.approve_current_ideas, review_cards=args.review)
        else:
            result = collect(token, build_opener(NoRedirect()), map_path, approval_path, valid_aliases,
                             include_ideas=args.include_ideas)
        dry.publish(result, OUTPUT)
    except (dry.ImportErrorSafe, review.ReviewError, aliases.AliasMapError) as exc:
        print("Import failed: " + str(exc).replace(token, "[REDACTED]") +
              ". No new inventory was published.", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, KeyboardInterrupt):
        print("Import failed; no new inventory was published.", file=sys.stderr)
        return 1
    ideas_summary = (f"{len(result['ideas'])} Ideas groups" if result.get("ideas_status") == "read"
                     else "Ideas not read")
    print(f"Inventory: {len(result['cards'])} open cards; {ideas_summary}; "
          f"status: {result['status']}.")
    return 0 if result["status"] == "complete" else 3


if __name__ == "__main__":
    raise SystemExit(main())
