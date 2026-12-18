"""Offline tests for the narrowly scoped Notion metadata probe."""
import contextlib
import importlib.util
import io
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError


PATH = Path(__file__).resolve().parents[1] / "scripts" / "notion_probe.py"
SPEC = importlib.util.spec_from_file_location("notion_probe", PATH)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


class Response:
    def __init__(self, value):
        self.content = value if isinstance(value, bytes) else json.dumps(value).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.content[:size]


class Opener:
    def __init__(self, replies):
        self.replies = replies
        self.requests = []

    def open(self, request, timeout):
        self.requests.append((request, timeout))
        value = self.replies[request.full_url]
        if isinstance(value, Exception):
            raise value
        return Response(value)


def fixtures():
    pages = {
        probe.BASE_URL + "/pages/" + page_id: {
            "object": "page", "id": page_id, "properties": {"secret": "PRIVATE PAGE CONTENT"}
        }
        for page_id in probe.PAGES.values()
    }
    pages[probe.BASE_URL + "/data_sources/" + probe.TODO_SOURCE] = {
        "object": "data_source", "id": probe.TODO_SOURCE,
        "parent": {"type": "database_id", "database_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"},
        "properties": {
            "Name": {"id": "title", "type": "title"},
            "Record": {"id": "abc", "type": "relation", "relation": {"secret": "PRIVATE RELATION"}},
        },
        "description": [{"text": {"content": "PRIVATE SOURCE DESCRIPTION"}}],
    }
    return pages


class ProbeTests(unittest.TestCase):
    def test_missing_token_never_opens_connection(self):
        for token in ("", "  "):
            with self.subTest(token=token), patch.dict(os.environ, {"NOTION_TOKEN": token}), \
                    patch.object(probe, "build_opener") as create, contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(probe.main(), 2)
                create.assert_not_called()

    def test_exact_get_endpoints_and_filtered_metadata(self):
        opener = Opener(fixtures())
        result = probe.run("fake-token", opener)
        self.assertEqual(result["errors"], {})
        self.assertEqual(set(result["pages"]), set(probe.PAGES))
        self.assertEqual(result["to_do_data_source"]["parent"], {
            "id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "object": "database"
        })
        self.assertEqual(result["to_do_data_source"]["properties"], [
            {"name": "Name", "id": "title", "type": "title"},
            {"name": "Record", "id": "abc", "type": "relation"},
        ])
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertEqual({req.full_url for req, _ in opener.requests},
                         {probe.BASE_URL + path for path in probe.ALLOWED_PATHS})
        self.assertEqual(len(opener.requests), 3)
        for request, timeout in opener.requests:
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(request.get_header("Notion-version"), "2026-12-01")
            self.assertEqual(request.get_header("Authorization"), "Bearer fake-token")
            self.assertEqual(timeout, 15)

    def test_disallowed_paths_cannot_reach_opener_and_redirects_are_rejected(self):
        opener = Opener({})
        for path in ("/search", "/pages/other", "/blocks/" + probe.PAGES["Ideas"] + "/children",
                     "/data_sources/" + probe.TODO_SOURCE + "/query", "/databases/other"):
            with self.subTest(path=path), self.assertRaises(probe.ProbeError):
                probe.get_metadata(path, "fake-token", opener)
        self.assertEqual(opener.requests, [])
        self.assertIsNone(probe.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.com"))

    def test_http_and_invalid_response_errors_are_explicit_and_never_echo_body(self):
        replies = fixtures()
        urls = list(replies)
        replies[urls[0]] = HTTPError(urls[0], 403, "fake-token PRIVATE", {}, None)
        replies[urls[1]] = URLError("fake-token PRIVATE")
        replies[urls[2]] = b"PRIVATE fake-token invalid JSON"
        result = probe.run("fake-token", Opener(replies))
        self.assertEqual(result["errors"], {
            "To Do": "Notion returned HTTP 403",
            "Ideas": "Notion connection failed",
            "To Do data source": "Invalid metadata response",
        })
        self.assertNotIn("PRIVATE", json.dumps(result))
        self.assertNotIn("fake-token", json.dumps(result))

    def test_unexpected_identity_and_invalid_parent_fail_closed(self):
        replies = fixtures()
        replies[next(iter(replies))]["id"] = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        replies[probe.BASE_URL + "/data_sources/" + probe.TODO_SOURCE]["parent"] = {
            "type": "page_id", "page_id": probe.PAGES["To Do"]
        }
        result = probe.run("fake-token", Opener(replies))
        self.assertEqual(set(result["errors"]), {"To Do", "To Do data source"})
        self.assertIsNone(result["to_do_data_source"])

    def test_output_redacts_token_before_json_escaping_and_returns_failure(self):
        token = 'token"secret'
        replies = fixtures()
        source = replies[probe.BASE_URL + "/data_sources/" + probe.TODO_SOURCE]
        source["properties"][f"private {token}"] = {"id": token, "type": "rich_text"}
        page_url = probe.BASE_URL + "/pages/" + probe.PAGES["Ideas"]
        replies[page_url] = HTTPError(page_url, 404, "private", {}, None)
        output = io.StringIO()
        with patch.dict(os.environ, {"NOTION_TOKEN": token}), \
                patch.object(probe, "build_opener", return_value=Opener(replies)), \
                contextlib.redirect_stdout(output):
            self.assertEqual(probe.main(), 1)
        payload = json.loads(output.getvalue())
        self.assertEqual(payload["to_do_data_source"]["properties"][-1]["name"], "private [REDACTED]")
        self.assertEqual(payload["to_do_data_source"]["properties"][-1]["id"], "[REDACTED]")
        self.assertNotIn(token, output.getvalue())
        self.assertEqual(payload["errors"]["Ideas"], "Notion returned HTTP 404")

    def test_success_exit_and_response_size_limit(self):
        output = io.StringIO()
        with patch.dict(os.environ, {"NOTION_TOKEN": "fake-token"}), \
                patch.object(probe, "build_opener", return_value=Opener(fixtures())), \
                contextlib.redirect_stdout(output):
            self.assertEqual(probe.main(), 0)
        self.assertEqual(json.loads(output.getvalue())["errors"], {})
        url = probe.BASE_URL + "/pages/" + probe.PAGES["Ideas"]
        with self.assertRaisesRegex(probe.ProbeError, "size limit"):
            probe.get_metadata("/pages/" + probe.PAGES["Ideas"], "fake-token",
                               Opener({url: b"x" * (probe.MAX_RESPONSE_BYTES + 1)}))


if __name__ == "__main__":
    unittest.main()
