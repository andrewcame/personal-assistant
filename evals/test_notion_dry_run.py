"""Offline tests for the Notion content-free dry-run."""
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("notion_dry_run", ROOT / "scripts" / "notion_dry_run.py")
dry = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dry)

CARD_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
CARD_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
STATUS = "status%3Aid"
PRIORITY = "priority-id"
RECORD = "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee"


def card(card_id):
    return {
        "object": "page", "id": card_id,
        "parent": {"type": "data_source_id", "data_source_id": dry.TODO_SOURCE},
        "properties": {
            "Status": {"type": "status", "status": {"id": STATUS, "name": "PRIVATE STATUS"}},
            "Priority": {"type": "select", "select": {"id": PRIORITY, "name": "PRIVATE PRIORITY"}},
            "Record": {"type": "multi_select", "multi_select": [{"id": RECORD, "name": "PRIVATE TAG"}]},
        },
        "url": "https://example.test/PRIVATE",
    }


def listing(results, cursor=None, **extra):
    return {"object": "list", "results": results, "has_more": cursor is not None,
            "next_cursor": cursor, **extra}


class Response:
    def __init__(self, value):
        self.content = value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.content[:size]


class Opener:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        value = next(self.replies)
        if isinstance(value, Exception):
            raise value
        return Response(value)


class DryRunTests(unittest.TestCase):
    def test_paginated_query_uses_only_noncontent_fields_and_stable_ids(self):
        opener = Opener([listing([card(CARD_B)], "opaque cursor"), listing([card(CARD_A)])])
        snapshot = dry.collect("fake-token", opener)
        self.assertEqual([item["id"] for item in snapshot["cards"]], [CARD_A, CARD_B])
        self.assertEqual(snapshot["cards"][0]["record_option_ids"], [RECORD])
        self.assertEqual(snapshot["cards"][0]["status_option_id"], STATUS)
        self.assertEqual(snapshot["ideas"]["status"], "not_read_content_gate")
        self.assertEqual(snapshot["mapping_approval"], "required")
        self.assertNotIn("PRIVATE", json.dumps(snapshot))
        self.assertNotIn("fake-token", json.dumps(snapshot))
        self.assertEqual(len(opener.requests), 2)
        for index, (req, timeout) in enumerate(opener.requests):
            url = urlsplit(req.full_url)
            self.assertEqual((req.get_method(), url.scheme, url.netloc, url.path),
                             ("POST", "https", "api.notion.com", "/v1" + dry.TODO_PATH))
            self.assertEqual(parse_qs(url.query), {"filter_properties": ["Status", "Priority", "Record"]})
            self.assertEqual(req.get_header("Notion-version"), "2026-12-01")
            self.assertEqual(req.get_header("Content-type"), "application/json")
            self.assertEqual(timeout, 15)
            body = json.loads(req.data)
            self.assertEqual(body["result_type"], "page")
            self.assertEqual(body.get("start_cursor"), None if index == 0 else "opaque cursor")
            self.assertEqual(set(body), {"page_size", "result_type"} | ({"start_cursor"} if index else set()))

    def test_every_other_method_and_path_is_rejected_without_network(self):
        opener = Opener([])
        reader = dry.Reader("fake-token", opener)
        for method, path in (
            ("GET", dry.TODO_PATH), ("PATCH", dry.TODO_PATH), ("POST", "/search"),
            ("POST", "/data_sources/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa/query"),
            ("GET", "/blocks/" + dry.PAGES["Ideas"] + "/children"),
            ("GET", "/pages/" + CARD_A), ("POST", "/pages"),
        ):
            with self.subTest(method=method, path=path), self.assertRaises(dry.ImportErrorSafe):
                reader.request(method, path)
        self.assertEqual(opener.requests, [])

    def test_incomplete_capped_results_fail_on_any_response(self):
        incomplete = {"type": "incomplete", "incomplete_reason": "query_result_limit_reached"}
        cases = [
            [listing([], request_status=incomplete)],
            [listing([card(CARD_A)], "more", request_status=incomplete)],
            [listing([card(CARD_A)], "more"), listing([], request_status=incomplete)],
            [listing([], request_status={"type": "unknown"})],
            [listing([], request_status=None)],
        ]
        for replies in cases:
            with self.subTest(replies=replies), self.assertRaises(dry.ImportErrorSafe):
                dry.collect("fake-token", Opener(replies))

    def test_pagination_malformed_repeats_and_limits_fail_closed(self):
        cases = [
            [listing([], "loop"), listing([], "loop")],
            [{"object": "list", "results": [], "has_more": True, "next_cursor": None}],
            [{"object": "list", "results": [], "has_more": False, "next_cursor": "unexpected"}],
            [{"object": "list", "results": [], "has_more": False}],
            [{"object": "error", "results": [], "has_more": False, "next_cursor": None}],
        ]
        for replies in cases:
            with self.subTest(replies=replies), self.assertRaises(dry.ImportErrorSafe):
                dry.collect("fake-token", Opener(replies))
        with patch.object(dry, "MAX_ITEMS", 1), self.assertRaises(dry.ImportErrorSafe):
            dry.collect("fake-token", Opener([listing([card(CARD_A), card(CARD_B)])]))
        with patch.object(dry, "MAX_PAGES", 2), self.assertRaises(dry.ImportErrorSafe):
            dry.collect("fake-token", Opener([listing([], "first"), listing([], "second")]))

    def test_inventory_order_is_independent_of_card_and_tag_order(self):
        a = card(CARD_A)
        a["properties"]["Record"]["multi_select"].append({"id": STATUS, "name": "PRIVATE"})
        first = dry.collect("fake-token", Opener([listing([a, card(CARD_B)])]))
        a["properties"]["Record"]["multi_select"].reverse()
        second = dry.collect("fake-token", Opener([listing([card(CARD_B), a])]))
        self.assertEqual(first, second)

    def test_invalid_page_data_and_unrequested_content_fail_closed(self):
        invalid = card(CARD_A)
        invalid["properties"]["Record"]["type"] = "relation"
        wrong_parent = card(CARD_A)
        wrong_parent["parent"]["data_source_id"] = CARD_B
        title = card(CARD_A)
        title["properties"]["Name"] = {"type": "title", "title": [{"plain_text": "PRIVATE TITLE"}]}
        duplicate = [card(CARD_A), card(CARD_A)]
        for results in ([invalid], [wrong_parent], [title], duplicate, [{"object": "page"}]):
            with self.subTest(results=results), self.assertRaises(dry.ImportErrorSafe):
                dry.collect("fake-token", Opener([listing(results)]))

    def test_option_identifiers_are_preserved_opaque_and_nullable(self):
        page = card(CARD_A)
        page["properties"]["Status"]["status"] = None
        page["properties"]["Priority"]["select"] = None
        page["properties"]["Record"]["multi_select"] = [
            {"id": "a%2Fb", "name": "PRIVATE"},
            {"id": "short", "name": "PRIVATE"},
            {"id": RECORD, "name": "PRIVATE"},
        ]
        result = dry.card_metadata(page)
        self.assertIsNone(result["status_option_id"])
        self.assertIsNone(result["priority_option_id"])
        self.assertEqual(result["record_option_ids"], sorted(["a%2Fb", "short", RECORD]))

    def test_safe_identifier_diagnostics_for_invalid_page_parent_and_options(self):
        for parent in (None, {}, {"type": "page_id"}, {"type": "data_source_id", "data_source_id": None},
                       {"type": "data_source_id", "data_source_id": "PRIVATE"}):
            page = card(CARD_A)
            page["parent"] = parent
            expected = "Invalid To Do parent" if not isinstance(parent, dict) or parent.get("type") != "data_source_id" else "Invalid data source identifier"
            with self.subTest(parent=parent), self.assertRaisesRegex(dry.ImportErrorSafe, expected):
                dry.card_metadata(page)
        page = card("PRIVATE")
        with self.assertRaisesRegex(dry.ImportErrorSafe, "Invalid page identifier"):
            dry.card_metadata(page)
        for invalid in (None, "", " ", 12, [], "x" * 1025):
            page = card(CARD_A)
            page["properties"]["Status"]["status"] = {"id": invalid}
            with self.subTest(option=invalid), self.assertRaisesRegex(dry.ImportErrorSafe, "Invalid option identifier"):
                dry.card_metadata(page)

    def test_missing_token_and_errors_do_not_leak_or_publish(self):
        for token in ("", " "):
            with patch.dict(os.environ, {"NOTION_TOKEN": token}), \
                    patch.object(dry, "build_opener") as create, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(dry.main(), 2)
                create.assert_not_called()
        errors = [
            HTTPError("https://example.test", 403, "fake-token PRIVATE", {}, None),
            URLError("fake-token PRIVATE"), b"fake-token PRIVATE invalid json",
        ]
        for error in errors:
            stream = io.StringIO()
            with self.subTest(error=type(error).__name__), \
                    patch.dict(os.environ, {"NOTION_TOKEN": "fake-token"}), \
                    patch.object(dry, "build_opener", return_value=Opener([error])), \
                    patch.object(dry, "publish") as publish, contextlib.redirect_stderr(stream):
                self.assertEqual(dry.main(), 1)
                publish.assert_not_called()
                self.assertNotIn("PRIVATE", stream.getvalue())
                self.assertNotIn("fake-token", stream.getvalue())

    def test_publish_is_separate_from_dashboard_and_preserves_old_on_failure(self):
        self.assertEqual(dry.OUTPUT, ROOT / "reports" / "notion-import-dry-run.json")
        snapshot = dry.collect("fake-token", Opener([listing([card(CARD_A)])]))
        with tempfile.TemporaryDirectory() as temp:
            destination = Path(temp) / "reports" / "notion-import-dry-run.json"
            dry.publish(snapshot, destination)
            self.assertEqual(json.loads(destination.read_text(encoding="utf-8")), snapshot)
            existing = destination.read_bytes()
            with patch.object(dry.os, "replace", side_effect=OSError("PRIVATE fake-token")):
                with self.assertRaises(OSError):
                    dry.publish({"replacement": True}, destination)
            self.assertEqual(destination.read_bytes(), existing)
            self.assertEqual([p.name for p in destination.parent.iterdir()], [destination.name])

    def test_success_stdout_is_counts_only(self):
        stream = io.StringIO()
        with patch.dict(os.environ, {"NOTION_TOKEN": "fake-token"}), \
                patch.object(dry, "build_opener", return_value=Opener([listing([card(CARD_A)])])), \
                patch.object(dry, "publish") as publish, contextlib.redirect_stdout(stream):
            self.assertEqual(dry.main(), 0)
            publish.assert_called_once()
        self.assertIn("1 active cards", stream.getvalue())
        self.assertNotIn("PRIVATE", stream.getvalue())
        self.assertNotIn("fake-token", stream.getvalue())


if __name__ == "__main__":
    unittest.main()
