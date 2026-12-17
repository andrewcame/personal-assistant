#!/usr/bin/env python3
"""Read approved Notion sources into a content-free local inventory."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from notion_probe import (
    API_VERSION, BASE_URL, MAX_RESPONSE_BYTES, NoRedirect, PAGES, ProbeError,
    TODO_SOURCE, canonical_id,
)


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "reports" / "notion-import-dry-run.json"
TODO_PATH = f"/data_sources/{TODO_SOURCE}/query"
PROPERTIES = ("Status", "Priority", "Record")
MAX_ITEMS = 10000
MAX_PAGES = 1000


class ImportErrorSafe(Exception):
    """A diagnostic that never contains Notion content or credentials."""

    def __init__(self, message, *, reason="invalid-response"):
        super().__init__(message)
        self.reason = reason


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(_value):
    raise ValueError("Invalid JSON number")


def safe_id(value, category):
    try:
        return canonical_id(value)
    except ProbeError:
        raise ImportErrorSafe(f"Invalid {category} identifier") from None


def option_id(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ImportErrorSafe("Invalid option value")
    identifier = value.get("id")
    if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 1024:
        raise ImportErrorSafe("Invalid option identifier")
    return identifier


def card_metadata(page):
    if not isinstance(page, dict) or page.get("object") != "page":
        raise ImportErrorSafe("Invalid To Do page")
    parent = page.get("parent")
    if not isinstance(parent, dict) or parent.get("type") != "data_source_id":
        raise ImportErrorSafe("Invalid To Do parent")
    if safe_id(parent.get("data_source_id"), "data source") != TODO_SOURCE:
        raise ImportErrorSafe("To Do page has an unexpected source")
    props = page.get("properties")
    if not isinstance(props, dict) or set(props) != set(PROPERTIES):
        raise ImportErrorSafe("Missing To Do properties")
    for name, kind in (("Status", "status"), ("Priority", "select"), ("Record", "multi_select")):
        prop = props.get(name)
        if not isinstance(prop, dict) or prop.get("type") != kind or kind not in prop:
            raise ImportErrorSafe("Missing or invalid To Do property")
    records = props["Record"]["multi_select"]
    if not isinstance(records, list) or any(not isinstance(item, dict) for item in records):
        raise ImportErrorSafe("Invalid Record tags")
    record_ids = [option_id(item) for item in records]
    if len(record_ids) != len(set(record_ids)):
        raise ImportErrorSafe("Duplicate Record tags")
    return {"id": safe_id(page.get("id"), "page"),
            "status_option_id": option_id(props["Status"]["status"]),
            "priority_option_id": option_id(props["Priority"]["select"]),
            "record_option_ids": sorted(record_ids)}


class Reader:
    def __init__(self, token, opener):
        self.token = token
        self.opener = opener

    def request(self, method, path, cursor=None):
        if cursor is not None and (not isinstance(cursor, str) or not cursor or len(cursor) > 1024):
            raise ImportErrorSafe("Invalid pagination cursor")
        if method != "POST" or path != TODO_PATH:
            raise ImportErrorSafe("Requested endpoint is outside the approved scope")
        query = [("filter_properties", name) for name in PROPERTIES]
        params = {"page_size": 100, "result_type": "page"}
        if cursor is not None:
            params["start_cursor"] = cursor
        body = json.dumps(params).encode("utf-8")
        return self._fetch(method, path, query, body)

    def _fetch(self, method, path, query, body):
        headers = {"Authorization": f"Bearer {self.token}", "Notion-Version": API_VERSION}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = Request(BASE_URL + path + "?" + urlencode(query), data=body, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=15) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
        except HTTPError as exc:
            if type(exc.code) is int and 100 <= exc.code <= 599:
                reason = "authentication" if exc.code in (401, 403) else "http-status"
                raise ImportErrorSafe(f"Notion returned HTTP {exc.code}", reason=reason) from None
            raise ImportErrorSafe("Notion returned an HTTP error") from None
        except (URLError, OSError, TimeoutError, ValueError):
            raise ImportErrorSafe("Notion connection failed", reason="connection") from None
        if len(data) > MAX_RESPONSE_BYTES:
            raise ImportErrorSafe("Notion response exceeded size limit")
        try:
            payload = json.loads(data, object_pairs_hook=unique_pairs, parse_constant=invalid_constant)
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise ImportErrorSafe("Invalid Notion response") from None
        if not isinstance(payload, dict):
            raise ImportErrorSafe("Invalid Notion response")
        return payload

    def pages(self, method, path):
        cursor = None
        seen_cursors = set()
        count = 0
        for _ in range(MAX_PAGES):
            payload = self.request(method, path, cursor)
            status = payload.get("request_status", {"type": "complete"})
            if not isinstance(status, dict) or status.get("type") != "complete":
                raise ImportErrorSafe("Notion reported incomplete or invalid results")
            results, has_more = payload.get("results"), payload.get("has_more")
            if payload.get("object") != "list" or not isinstance(results, list) or type(has_more) is not bool:
                raise ImportErrorSafe("Invalid paginated response")
            if "next_cursor" not in payload:
                raise ImportErrorSafe("Invalid paginated response")
            next_cursor = payload["next_cursor"]
            if has_more:
                if (not isinstance(next_cursor, str) or not next_cursor or len(next_cursor) > 1024
                        or next_cursor in seen_cursors):
                    raise ImportErrorSafe("Invalid or repeated pagination cursor")
                seen_cursors.add(next_cursor)
            elif next_cursor is not None:
                raise ImportErrorSafe("Invalid paginated response")
            count += len(results)
            if count >= MAX_ITEMS:
                raise ImportErrorSafe("Notion result limit reached")
            yield from results
            if not has_more:
                return
            cursor = next_cursor
        raise ImportErrorSafe("Notion pagination limit exceeded")

    def cards(self):
        cards = [card_metadata(page) for page in self.pages("POST", TODO_PATH)]
        if len({card["id"] for card in cards}) != len(cards):
            raise ImportErrorSafe("Duplicate To Do page")
        return sorted(cards, key=lambda card: card["id"])

def collect(token, opener):
    reader = Reader(token, opener)
    return {"schema_version": 1, "content": "omitted", "mapping_approval": "required",
            "to_do_source_id": TODO_SOURCE, "to_do_scope": "active_not_trashed",
            "ideas": {"page_id": PAGES["Ideas"], "status": "not_read_content_gate"},
            "cards": reader.cards()}


def publish(snapshot, output=OUTPUT):
    directory = output.parent
    if directory.is_symlink() or output.is_symlink():
        raise ImportErrorSafe("Invalid private output location")
    directory.mkdir(exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                         prefix=".notion-import-", delete=False, newline="\n") as handle:
            temporary = Path(handle.name)
            json.dump(snapshot, handle, ensure_ascii=True, indent=2)
            handle.write("\n")
        os.replace(temporary, output)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    token = os.environ.get("NOTION_TOKEN", "")
    if not token or not token.strip():
        print("NOTION_TOKEN is missing; no requests were made.", file=sys.stderr)
        return 2
    try:
        snapshot = collect(token, build_opener(NoRedirect()))
        if token in json.dumps(snapshot, ensure_ascii=True):
            raise ImportErrorSafe("Output failed credential safety check")
        publish(snapshot)
    except (ImportErrorSafe, OSError) as exc:
        if isinstance(exc, ImportErrorSafe):
            message = str(exc).replace(token, "[REDACTED]")
        else:
            message = "Unable to write the local inventory"
        print(f"Dry-run failed: {message}. No new inventory was published.", file=sys.stderr)
        return 1
    print(f"Dry-run complete: {len(snapshot['cards'])} active cards. "
          "Ideas not read; content and mapping approval remain required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
