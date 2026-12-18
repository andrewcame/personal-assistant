"""Offline synthetic fixtures for the review-gated Notion inventory."""
import io
import json
import contextlib
import datetime as dt
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import notion_alias_map as aliases
import notion_content_import as content
import notion_dry_run as dry
import notion_local_review as review
import notion_timed_ideas as timed

CARD_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
CARD_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
ROOT_A = "11111111-1111-1111-1111-111111111111"
ROOT_B = "22222222-2222-2222-2222-222222222222"
CHILD = "33333333-3333-3333-3333-333333333333"
DESC = "44444444-4444-4444-4444-444444444444"
OPTION = "55555555-5555-5555-5555-555555555555"
DONE_OPTION = "66666666-6666-6666-6666-666666666666"
PRIVATE = "Fictional Person"
MAP = aliases.validate_map(
    {"schema_version": 1, "mappings": [{"name": PRIVATE, "alias": "ZZ"}]}, {"ZZ"})


def option(name):
    return {"id": OPTION, "name": name}


def card(card_id, tags):
    return {"object": "page", "id": card_id, "last_edited_time": "2026-12-16T12:00:00.000Z",
            "parent": {"type": "data_source_id", "data_source_id": dry.TODO_SOURCE},
            "properties": {
                "Name": {"type": "title", "title": [{"plain_text": PRIVATE + " task"}]},
                "Status": {"type": "status", "status": option("To Do")},
                "Priority": {"type": "select", "select": None},
                "Due date": {"type": "date", "date": None},
                "Record": {"type": "multi_select", "multi_select": [option(tag) for tag in tags]},
            }}


def block(block_id, parent, text, *, nested=False, kind="bulleted_list_item", page=True):
    parent_type = "page_id" if page else "block_id"
    value = {"rich_text": [{"plain_text": text}]}
    if kind == "to_do":
        value["checked"] = False
    return {"object": "block", "id": block_id, "last_edited_time": "2026-12-16T12:00:00.000Z",
            "parent": {"type": parent_type, parent_type: parent},
            "type": kind, "has_children": nested, kind: value}


def listing(results, next_cursor=None, **extra):
    return {"object": "list", "results": results, "has_more": next_cursor is not None,
            "next_cursor": next_cursor, **extra}


def source():
    return {"object": "data_source", "id": dry.TODO_SOURCE, "properties": {
        "Status": {"type": "status", "status": {
            "options": [option("Arbitrary open label"), {"id": DONE_OPTION, "name": "Arbitrary closed label"}],
            "groups": [{"name": "To-do", "option_ids": [OPTION]},
                       {"name": "In progress", "option_ids": []},
                       {"name": "Complete", "option_ids": [DONE_OPTION]}]}}}}


class Response:
    def __init__(self, value):
        self.data = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.data[:size]


class Opener:
    def __init__(self, *, incomplete=False, missing_reason=False, waiting=False):
        self.requests = []
        self.incomplete = incomplete
        self.missing_reason = missing_reason
        self.waiting = waiting

    def open(self, request, timeout):
        self.requests.append(request)
        url = urlsplit(request.full_url)
        query = parse_qs(url.query)
        if url.path == "/v1" + content.SOURCE_PATH:
            return Response(source())
        if request.get_method() == "POST":
            body = json.loads(request.data)
            if body.get("start_cursor") == "next":
                return Response(listing([card(CARD_B, ["IN PROGRESS"])]))
            return Response(listing([card(CARD_A, ["WAITING" if self.waiting else "BLOCKED"])], "next",
                                    **({"request_status": {"type": "incomplete"}} if self.incomplete else {})))
        path = url.path
        cursor = query.get("start_cursor", [None])[0]
        if path.endswith("/" + content.PAGES["Ideas"] + "/children"):
            if cursor:
                return Response(listing([block(ROOT_B, content.PAGES["Ideas"], "Other idea", kind="to_do")]))
            return Response(listing([block(ROOT_A, content.PAGES["Ideas"], PRIVATE + " idea",
                                           nested=True)], "idea-cursor"))
        if path.endswith("/" + ROOT_A + "/children"):
            return Response(listing([block(CHILD, ROOT_A, "Nested\nidea", page=False)]))
        if path.endswith("/" + CARD_A + "/children"):
            return Response(listing([] if self.missing_reason else [
                block(DESC, CARD_A, PRIVATE + " reason\nsecond line", kind="paragraph")]))
        raise AssertionError("Unexpected endpoint")


class ImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.map_path = Path(self.temp.name) / "map"
        self.approval_path = Path(self.temp.name) / "approvals"
        self.map_path.touch()
        self.approval_path.touch()
        self.store = {"schema_version": 1, "approvals": []}
        self.map = MAP
        patches = [
            patch.object(aliases, "load_map", side_effect=lambda *a: self.map),
            patch.object(review, "load_approval_store", side_effect=lambda *a: review.validate_store(self.store)),
            patch.object(review, "_record_approval", side_effect=self.add_approval),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def add_approval(self, path, record):
        self.store["approvals"] = [
            item for item in self.store["approvals"]
            if (item["kind"], item["item_id"]) != (record["kind"], record["item_id"])
        ] + [{**record, "attestation": dict(review.ATTESTATION)}]

    def collect(self, opener=None, interactive=None, **options):
        return content.collect("fake-secret-token", opener or Opener(), self.map_path,
                               self.approval_path, {"ZZ", "YY"}, interactive, **options)

    def add_bulk_approvals(self, path, records, attestation):
        for record in records:
            self.store["approvals"] = [
                entry for entry in self.store["approvals"]
                if (entry["kind"], entry["item_id"]) != (record["kind"], record["item_id"])
            ] + [{**record, "attestation": dict(attestation)}]

    def test_timed_workflow_uses_two_read_only_ideas_reads_after_recorded_consent(self):
        events = []

        class OrderedOpener(Opener):
            def open(self, request, timeout):
                events.append("request")
                return super().open(request, timeout)

        opener = OrderedOpener()
        clock = dt.datetime(2040, 1, 1, tzinfo=dt.timezone.utc)
        roots, mappings, confirmation, observed, attempted = timed.two_read_current(
            "fictional-secret-token", opener, lambda: MAP,
            lambda grant: events.append("grant"),
            lambda record: events.append("confirmation"),
            io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO(), lambda: clock)
        self.assertEqual(len(roots), 2)
        self.assertEqual(events[0], "grant")
        self.assertEqual(events.count("confirmation"), 1)
        first_requests = events.index("confirmation")
        self.assertGreater(first_requests, 1)
        self.assertTrue(all(event == "request" for event in events[first_requests + 1:]))
        self.assertEqual(len(opener.requests), 6)
        self.assertTrue(all(request.get_method() == "GET" for request in opener.requests))
        self.assertEqual(confirmation["mapping_revision"], review.mapping_revision(mappings))
        self.assertEqual((observed, attempted), (clock, clock))

    def test_explicit_bulk_ideas_approval_and_future_changes(self):
        self.collect(interactive=(io.StringIO("APPROVE\n" * 3), io.StringIO()))
        console = io.StringIO()
        with patch.object(review, "_record_approvals", side_effect=self.add_bulk_approvals):
            snapshot = self.collect(interactive=(io.StringIO("APPROVE CURRENT IDEAS\n"), console),
                                    include_ideas=True, bulk_ideas=True, review_cards=False)
        self.assertEqual(snapshot["status"], "complete")
        self.assertEqual(snapshot["ideas_status"], "read")
        self.assertEqual(len(snapshot["ideas"]), 2)
        self.assertEqual(len(self.store["approvals"]), 5)
        self.assertEqual(sum(entry["attestation"] == review.BULK_ATTESTATION
                             for entry in self.store["approvals"]), 2)
        self.assertIn("bulk attestation", console.getvalue())
        self.assertNotIn(PRIVATE, json.dumps(snapshot))
        self.assertNotIn(PRIVATE, json.dumps(self.store))
        self.assertEqual(self.collect(include_ideas=True), snapshot)

        class ChangedIdea(Opener):
            def open(self, request, timeout):
                if ROOT_A in urlsplit(request.full_url).path:
                    return Response(listing([block(CHILD, ROOT_A, "Changed", page=False)]))
                return super().open(request, timeout)
        changed = self.collect(ChangedIdea(), include_ideas=True)
        self.assertEqual([item["review_status"] for item in changed["ideas"]], ["pending", "approved"])
        self.assertIsNone(changed["ideas"][0]["content"])
        class NewIdea(Opener):
            def open(self, request, timeout):
                url = urlsplit(request.full_url)
                if url.path.endswith("/" + content.PAGES["Ideas"] + "/children") and \
                        parse_qs(url.query).get("start_cursor"):
                    return Response(listing([
                        block(ROOT_B, content.PAGES["Ideas"], "Other idea", kind="to_do"),
                        block("77777777-7777-7777-7777-777777777777", content.PAGES["Ideas"], "New idea")]))
                return super().open(request, timeout)
        newer = self.collect(NewIdea(), include_ideas=True)
        self.assertEqual([item["review_status"] for item in newer["ideas"]],
                         ["approved", "approved", "pending"])
        self.assertIsNone(newer["ideas"][2]["content"])
        self.map = aliases.validate_map(
            {"schema_version": 1, "mappings": [{"name": PRIVATE, "alias": "YY"}]}, {"YY"})
        stale = self.collect(include_ideas=True)
        self.assertTrue(all(item["review_status"] == "pending" for item in stale["ideas"]))

    def test_bulk_rejection_or_ambiguous_match_never_approves(self):
        with patch.object(review, "_record_approvals") as write:
            snapshot = self.collect(interactive=(io.StringIO("no\n"), io.StringIO()),
                                    include_ideas=True, bulk_ideas=True, review_cards=False)
            self.assertEqual(snapshot["status"], "partial_review_pending")
            self.assertTrue(all(item["content"] is None for item in snapshot["ideas"]))
            write.assert_not_called()
            self.map = aliases.validate_map({"schema_version": 1, "mappings": [
                {"name": "Fictional", "alias": "ZZ"}, {"name": PRIVATE, "alias": "YY"}]}, {"ZZ", "YY"})
            with self.assertRaises(review.ReviewError):
                self.collect(interactive=(io.StringIO("APPROVE CURRENT IDEAS\n"), io.StringIO()),
                             include_ideas=True, bulk_ideas=True, review_cards=False)
            write.assert_not_called()
        with self.assertRaises(review.ReviewError):
            self.collect(include_ideas=True, bulk_ideas=True)

    def test_incomplete_ideas_never_records_bulk_approval(self):
        class IncompleteIdeas(Opener):
            def open(self, request, timeout):
                if content.PAGES["Ideas"] in urlsplit(request.full_url).path:
                    return Response(listing([], request_status={"type": "incomplete"}))
                return super().open(request, timeout)
        with patch.object(review, "_record_approvals") as write, self.assertRaises(dry.ImportErrorSafe):
            self.collect(IncompleteIdeas(), (io.StringIO("APPROVE CURRENT IDEAS\n"), io.StringIO()),
                         include_ideas=True, bulk_ideas=True, review_cards=False)
        write.assert_not_called()

    def test_pagination_groups_and_descriptions_require_review(self):
        opener = Opener()
        snapshot = self.collect(opener)
        self.assertEqual(snapshot["status"], "partial_review_pending")
        self.assertEqual((len(snapshot["cards"]), len(snapshot["ideas"])), (2, 0))
        self.assertEqual(snapshot["ideas_status"], "not_read_deferred")
        self.assertEqual(snapshot["cards"][0]["description"]["review_status"], "pending")
        self.assertEqual(snapshot["cards"][1]["description"]["review_status"], "not_requested")
        self.assertNotIn(PRIVATE, json.dumps(snapshot))
        self.assertNotIn("reason", json.dumps(snapshot))
        self.assertEqual(self.store["approvals"], [])
        self.assertEqual(sum(r.get_method() == "POST" for r in opener.requests), 2)
        for req in opener.requests:
            parsed = urlsplit(req.full_url)
            self.assertEqual(parsed.netloc, "api.notion.com")
            self.assertEqual(req.get_header("Notion-version"), "2026-12-01")
            if req.get_method() == "POST":
                self.assertEqual(parsed.path, "/v1" + dry.TODO_PATH)
                self.assertEqual(parse_qs(parsed.query)["filter_properties"], list(content.FIELDS))
                self.assertEqual(json.loads(req.data)["filter"],
                                 {"or": [{"property": "Status", "status": {"equals": "Arbitrary open label"}}]})
            else:
                self.assertNotIn(CARD_B, parsed.path)
                self.assertNotIn(content.PAGES["Ideas"], parsed.path)

    def test_completed_cards_are_not_reviewed_or_saved(self):
        class WithCompleted(Opener):
            def open(self, request, timeout):
                if request.get_method() == "POST":
                    closed = card(CARD_B, ["BLOCKED"])
                    closed["properties"]["Status"]["status"] = {"id": DONE_OPTION, "name": "Not named Done"}
                    closed["properties"]["Name"]["title"] = None
                    return Response(listing([card(CARD_A, []), closed]))
                return super().open(request, timeout)
        opener = WithCompleted()
        snapshot = self.collect(opener, (io.StringIO("APPROVE\n"), io.StringIO()))
        self.assertEqual([item["id"] for item in snapshot["cards"]], [CARD_A])
        self.assertEqual(snapshot["status"], "complete")
        self.assertEqual(len(self.store["approvals"]), 1)
        self.assertFalse(any(CARD_B in request.full_url for request in opener.requests))

    def test_missing_or_ambiguous_classification_prevents_content_query(self):
        invalid = []
        missing = source()
        missing["properties"] = {}
        invalid.append(missing)
        ambiguous = source()
        ambiguous["properties"]["Status"]["status"]["groups"][2]["option_ids"].append(OPTION)
        invalid.append(ambiguous)
        unknown = source()
        unknown["properties"]["Status"]["status"]["groups"][2]["name"] = "Custom group"
        invalid.append(unknown)
        malformed = source()
        malformed["properties"]["Status"]["status"]["groups"][2]["name"] = []
        invalid.append(malformed)
        for metadata in invalid:
            class BadSource(Opener):
                def open(self, request, timeout):
                    self.requests.append(request)
                    return Response(metadata)
            opener = BadSource()
            with self.subTest(metadata=metadata), self.assertRaises(dry.ImportErrorSafe):
                self.collect(opener)
            self.assertEqual(len(opener.requests), 1)
            self.assertEqual(opener.requests[0].get_method(), "GET")
        class UnknownCard(Opener):
            def open(self, request, timeout):
                if request.get_method() == "POST":
                    page = card(CARD_A, [])
                    page["properties"]["Status"]["status"] = None
                    return Response(listing([page]))
                return super().open(request, timeout)
        with self.assertRaises(dry.ImportErrorSafe):
            self.collect(UnknownCard())

    def test_flagged_description_keeps_nested_pagination(self):
        class Nested(Opener):
            def open(self, request, timeout):
                url = urlsplit(request.full_url)
                if CARD_A in url.path:
                    if parse_qs(url.query).get("start_cursor"):
                        return Response(listing([block(ROOT_B, CARD_A, "Second reason")]))
                    return Response(listing([block(ROOT_A, CARD_A, "First reason", nested=True)], "next"))
                return super().open(request, timeout)
        snapshot = self.collect(Nested(), (io.StringIO("APPROVE\n" * 3), io.StringIO()))
        description = snapshot["cards"][0]["description"]["content"]
        self.assertEqual(description[0]["children"][0]["text"], "Nested\nidea")
        self.assertEqual(description[1]["text"], "Second reason")

    def test_review_each_item_then_unchanged_run_and_stale_changes(self):
        local_console = io.StringIO()
        approved = self.collect(interactive=(io.StringIO("APPROVE\n" * 5), local_console))
        self.assertEqual(approved["status"], "complete")
        self.assertEqual(len(self.store["approvals"]), 3)
        self.assertNotIn(PRIVATE, json.dumps(approved))
        self.assertIn("ZZ task", json.dumps(approved))
        self.assertNotIn(PRIVATE, json.dumps(self.store))
        self.assertEqual(approved["cards"][0]["description"]["content"][0]["text"],
                         "ZZ reason\nsecond line")
        self.assertIn("reason\n", local_console.getvalue())
        self.assertIn("| second line", local_console.getvalue())
        again = self.collect()
        self.assertEqual(again, approved)
        self.map = aliases.validate_map(
            {"schema_version": 1, "mappings": [{"name": PRIVATE, "alias": "YY"}]}, {"YY"})
        stale = self.collect()
        self.assertEqual(stale["status"], "partial_review_pending")
        self.assertTrue(all(item["review_status"] == "pending" for item in stale["cards"]))
        self.assertNotIn("YY task", json.dumps(stale))

    def test_changed_source_and_unapproved_changes_are_not_saved(self):
        self.collect(interactive=(io.StringIO("APPROVE\n" * 5), io.StringIO()))
        with patch.object(content, "card_data", side_effect=lambda page: {
            **card_data_original(page), "title": PRIVATE + " changed"
        }):
            stale = self.collect()
        self.assertEqual(stale["status"], "partial_review_pending")
        self.assertTrue(all(item["content"] is None for item in stale["cards"]))
        self.assertNotIn("changed", json.dumps(stale))

    def test_edit_timestamp_alone_invalidates_approval(self):
        self.collect(interactive=(io.StringIO("APPROVE\n" * 5), io.StringIO()))
        card_data_original = content.card_data
        with patch.object(content, "card_data", side_effect=lambda page: {
            **card_data_original(page), "edited": "2026-12-17T12:00:00.000Z"
        }):
            stale = self.collect()
        self.assertTrue(all(item["review_status"] == "pending" for item in stale["cards"]))

    def test_missing_reason_and_ambiguous_names_fail_closed(self):
        missing = self.collect(Opener(missing_reason=True))
        self.assertEqual(missing["cards"][0]["description"]["review_status"], "missing")
        self.map = aliases.validate_map(
            {"schema_version": 1, "mappings": [
                {"name": "Fictional", "alias": "ZZ"}, {"name": PRIVATE, "alias": "YY"}]}, {"ZZ", "YY"})
        ambiguous = self.collect()
        self.assertEqual(ambiguous["cards"][0]["review_status"], "ambiguous")
        self.assertIsNone(ambiguous["cards"][0]["content"])
        self.assertEqual(ambiguous["status"], "partial_review_pending")

    def test_waiting_description_is_read_but_in_progress_description_is_not(self):
        opener = Opener(waiting=True)
        snapshot = self.collect(opener)
        self.assertEqual(snapshot["cards"][0]["description"]["review_status"], "pending")
        self.assertEqual(snapshot["cards"][1]["description"]["review_status"], "not_requested")
        self.assertTrue(any(("/" + CARD_A + "/children") in req.full_url for req in opener.requests))
        self.assertFalse(any(("/" + CARD_B + "/children") in req.full_url for req in opener.requests))

    def test_special_record_flags_remain_unchanged_under_alias_substitution(self):
        mappings = aliases.validate_map(
            {"schema_version": 1, "mappings": [{"name": "WAITING", "alias": "ZZ"}]}, {"ZZ"})
        self.assertEqual(content.transform({"records": ["WAITING", "IN PROGRESS", "BLOCKED"]}, mappings),
                         {"records": ["WAITING", "IN PROGRESS", "BLOCKED"]})

    def test_later_incomplete_page_and_unsupported_linked_page_fail_closed(self):
        class BadLater(Opener):
            def open(self, request, timeout):
                result = super().open(request, timeout)
                url = urlsplit(request.full_url)
                if request.get_method() == "GET" and CARD_A in url.path:
                    return Response(listing([], request_status={"type": "incomplete"}))
                return result
        with self.assertRaises(dry.ImportErrorSafe):
            self.collect(BadLater())
        class LinkedPage(Opener):
            def open(self, request, timeout):
                result = super().open(request, timeout)
                if CARD_A in urlsplit(request.full_url).path:
                    return Response(listing([block(CHILD, CARD_A, "Never fetch", kind="child_page",
                                                   nested=True)]))
                return result
        opener = LinkedPage()
        with self.assertRaises(dry.ImportErrorSafe):
            self.collect(opener)
        self.assertFalse(any(CHILD in req.full_url for req in opener.requests))

    def test_incomplete_or_unsupported_source_never_becomes_a_snapshot(self):
        with self.assertRaises(dry.ImportErrorSafe):
            self.collect(Opener(incomplete=True))
        reader = content.Reader("fake-token", Opener())
        with self.assertRaises(dry.ImportErrorSafe):
            reader.request("GET", "/blocks/" + content.PAGES["Ideas"] + "/children")
        with self.assertRaises(dry.ImportErrorSafe):
            reader.request("GET", "/blocks/" + CARD_B + "/children")
        with self.assertRaises(dry.ImportErrorSafe):
            reader.request("POST", "/search")
        with self.assertRaises(dry.ImportErrorSafe):
            content.rich_text([{"plain_text": "x"}] * 25, title=True)
        self.assertEqual(len(content.rich_text([{"plain_text": "x"}] * 25)), 25)
        with patch.object(dry, "MAX_ITEMS", 1), self.assertRaises(dry.ImportErrorSafe):
            self.collect()

    def test_invalid_or_partial_page_properties_fail_closed(self):
        page = card(CARD_A, ["WAITING"])
        page["properties"]["Name"]["has_more"] = True
        with self.assertRaises(dry.ImportErrorSafe):
            content.card_data(page)
        page = card(CARD_A, ["WAITING"])
        page["properties"]["Record"]["multi_select"] = [None]
        with self.assertRaises(dry.ImportErrorSafe):
            content.card_data(page)
        page = card(CARD_A, [])
        page["parent"] = None
        with self.assertRaises(dry.ImportErrorSafe):
            content.card_data(page)
        page = card(CARD_A, [])
        page["last_edited_time"] = "PRIVATE malformed"
        with self.assertRaises(dry.ImportErrorSafe):
            content.card_data(page)

    def test_malformed_json_is_rejected_without_exposing_response(self):
        class BadResponse(Response):
            def read(self, size):
                return b'{"object":"list","object":"PRIVATE","results":[]}'

        class BadJson(Opener):
            def open(self, request, timeout):
                return BadResponse({})

        with self.assertRaises(dry.ImportErrorSafe) as caught:
            self.collect(BadJson())
        self.assertNotIn("PRIVATE", str(caught.exception))

    def test_token_in_source_is_not_rendered_or_persisted(self):
        class Leaking(Opener):
            def open(self, request, timeout):
                if request.get_method() == "POST":
                    page = card(CARD_A, [])
                    page["properties"]["Name"]["title"] = [{"plain_text": "fake-secret-token"}]
                    return Response(listing([page]))
                return super().open(request, timeout)
        console = io.StringIO()
        with self.assertRaises(review.ReviewError):
            self.collect(Leaking(), (io.StringIO("APPROVE\n"), console))
        self.assertNotIn("fake-secret-token", console.getvalue())
        self.assertEqual(self.store["approvals"], [])

    def test_main_reports_counts_or_safe_error_without_leaking_input(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        env = {"NOTION_TOKEN": "fake-secret-token", "NOTION_ALIAS_MAP": str(self.map_path),
               "NOTION_APPROVAL_FILE": str(self.approval_path)}
        with patch.dict(os.environ, env, clear=True), \
                patch.object(content, "collect", return_value={"status": "partial_review_pending",
                                                               "cards": [], "ideas": []}), \
                patch.object(content.dry, "publish") as publish, \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(content.main([]), 3)
            publish.assert_called_once()
        self.assertNotIn("fake-secret-token", stdout.getvalue() + stderr.getvalue())
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, env, clear=True), \
                patch.object(content, "collect", side_effect=dry.ImportErrorSafe("Notion returned HTTP 403")), \
                patch.object(content.dry, "publish") as publish, \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(content.main([]), 1)
            publish.assert_not_called()
        self.assertIn("HTTP 403", stderr.getvalue())
        self.assertNotIn("fake-secret-token", stdout.getvalue() + stderr.getvalue())

    def test_forged_hash_without_attestation_is_rejected(self):
        self.store["approvals"] = [{"kind": "todo_card", "item_id": CARD_A, "original_hash": "0" * 64}]
        with self.assertRaises(review.ReviewError):
            self.collect()


card_data_original = content.card_data

if __name__ == "__main__":
    unittest.main()
