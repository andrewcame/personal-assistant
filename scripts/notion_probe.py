#!/usr/bin/env python3
"""Inspect only the approved Notion pages and To Do data-source metadata."""
from __future__ import annotations

import json
import os
import sys
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


API_VERSION = "2026-12-01"
BASE_URL = "https://api.notion.com/v1"
PAGES = {
    "To Do": "3f9ea035-c7f1-8094-82f2-f2bab36e7a88",
    "Ideas": "376ea035-c7f1-80fd-9248-fcc4486f66d3",
}
TODO_SOURCE = "1fbea035-c7f1-8354-a218-0711ea45ecb7"
ALLOWED_PATHS = {f"/pages/{page_id}" for page_id in PAGES.values()} | {
    f"/data_sources/{TODO_SOURCE}"
}
MAX_RESPONSE_BYTES = 1_000_000


class ProbeError(Exception):
    """A safe, non-sensitive diagnostic for a failed metadata read."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def canonical_id(value):
    if not isinstance(value, str):
        raise ProbeError("Invalid metadata response")
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise ProbeError("Invalid metadata response") from None


def get_metadata(path, token, opener):
    if path not in ALLOWED_PATHS:
        raise ProbeError("Requested endpoint is outside the approved scope")
    request = Request(
        BASE_URL + path,
        headers={"Authorization": f"Bearer {token}", "Notion-Version": API_VERSION},
        method="GET",
    )
    try:
        with opener.open(request, timeout=15) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        raise ProbeError(f"Notion returned HTTP {exc.code}") from None
    except (URLError, OSError, TimeoutError, ValueError):
        raise ProbeError("Notion connection failed") from None
    if len(data) > MAX_RESPONSE_BYTES:
        raise ProbeError("Metadata response exceeded size limit")
    try:
        result = json.loads(data)
    except (ValueError, UnicodeDecodeError):
        raise ProbeError("Invalid metadata response") from None
    if not isinstance(result, dict):
        raise ProbeError("Invalid metadata response")
    return result


def page_metadata(data, expected_id):
    if data.get("object") != "page" or canonical_id(data.get("id")) != expected_id:
        raise ProbeError("Unexpected page metadata")
    return {"id": expected_id, "object": "page"}


def source_metadata(data):
    if data.get("object") != "data_source" or canonical_id(data.get("id")) != TODO_SOURCE:
        raise ProbeError("Unexpected data-source metadata")
    parent = data.get("parent")
    properties = data.get("properties")
    if not isinstance(parent, dict) or parent.get("type") != "database_id" or not isinstance(properties, dict):
        raise ProbeError("Invalid data-source metadata")
    database_id = canonical_id(parent.get("database_id"))
    schema = []
    for name, prop in properties.items():
        if (not isinstance(name, str) or not isinstance(prop, dict)
                or not isinstance(prop.get("id"), str) or not isinstance(prop.get("type"), str)):
            raise ProbeError("Invalid data-source property schema")
        schema.append({"name": name, "id": prop["id"], "type": prop["type"]})
    return {
        "id": TODO_SOURCE,
        "object": "data_source",
        "parent": {"id": database_id, "object": "database"},
        "properties": schema,
    }


def run(token, opener):
    result = {"api_version": API_VERSION, "pages": {}, "to_do_data_source": None, "errors": {}}
    for name, page_id in PAGES.items():
        try:
            result["pages"][name] = page_metadata(get_metadata(f"/pages/{page_id}", token, opener), page_id)
        except ProbeError as exc:
            result["errors"][name] = str(exc)
    try:
        result["to_do_data_source"] = source_metadata(
            get_metadata(f"/data_sources/{TODO_SOURCE}", token, opener)
        )
    except ProbeError as exc:
        result["errors"]["To Do data source"] = str(exc)
    return result


def redact(value, token):
    if isinstance(value, str):
        return value.replace(token, "[REDACTED]")
    if isinstance(value, list):
        return [redact(item, token) for item in value]
    if isinstance(value, dict):
        return {key: redact(item, token) for key, item in value.items()}
    return value


def main():
    token = os.environ.get("NOTION_TOKEN", "")
    if not token or not token.strip():
        print("NOTION_TOKEN is missing; no requests were made.", file=sys.stderr)
        return 2
    result = run(token, build_opener(NoRedirect()))
    # Metadata is untrusted too: do not echo a credential even if returned as a property name.
    output = json.dumps(redact(result, token), indent=2, ensure_ascii=True)
    print(output)
    return 1 if result["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
