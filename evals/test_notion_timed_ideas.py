"""Fictional tests for local consent and timed Ideas renewal primitives."""
import copy
import datetime as dt
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notion_alias_map
import notion_content_import as content
import notion_local_review as review
import notion_timed_ideas as timed

ROOT = {"id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "type": "paragraph",
        "edited": "2040-01-01T10:00:00Z", "text": "Fictional Name idea", "children": []}
MAPPINGS = notion_alias_map.validate_map(
    {"schema_version": 1, "mappings": [{"name": "Fictional Name", "alias": "ZZ"}]}, {"ZZ"})
NOW = dt.datetime(2040, 1, 1, 12, 0, tzinfo=dt.timezone.utc)


class TimedIdeasTests(unittest.TestCase):
    def setUp(self):
        record = content.record_for("idea_group", ROOT["id"], ROOT, content.transform(ROOT, MAPPINGS), MAPPINGS)
        self.store = {"schema_version": 1, "approvals": [{**record, "attestation": review.BULK_ATTESTATION}]}

    def test_explicit_read_consent(self):
        grant = timed.read_consent(io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
        self.assertEqual(dt.datetime.fromisoformat(grant["expires_at"]) - NOW, dt.timedelta(days=90))
        self.assertIsNone(timed.read_consent(io.StringIO("yes\n"), io.StringIO(), lambda: NOW))

    def test_renewal_needs_prior_exact_approval_and_explicit_final_confirmation(self):
        revision, records, proposals = timed.prepare([ROOT], MAPPINGS, self.store)
        self.assertEqual(proposals[0]["text"], "ZZ idea")
        output = io.StringIO()
        read_grant = timed.read_consent(io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
        confirmation = timed.confirm([ROOT], MAPPINGS, self.store, read_grant, NOW,
                                     io.StringIO("APPROVE CURRENT IDEAS\n"), output, lambda: NOW)
        self.assertEqual(confirmation["read_grant"], read_grant)
        self.assertNotIn("Fictional Name", str(confirmation))
        self.assertIn("ZZ idea", output.getvalue())
        self.assertIsNone(timed.confirm([ROOT], MAPPINGS, self.store, read_grant, NOW,
                                        io.StringIO("no\n"), io.StringIO(), lambda: NOW))

    def test_observation_must_follow_grant_and_precede_expiry(self):
        grant = timed.read_consent(io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
        for observed, clock in ((NOW - dt.timedelta(microseconds=1), NOW),
                                (NOW, NOW + dt.timedelta(days=90, microseconds=1))):
            with self.subTest(observed=observed, clock=clock), self.assertRaises(review.ReviewError):
                timed.confirm([ROOT], MAPPINGS, self.store, grant, observed,
                              io.StringIO("APPROVE CURRENT IDEAS\n"), io.StringIO(), lambda: clock)
        invalid = {**grant, "expires_at": (NOW + dt.timedelta(days=90, microseconds=1)).isoformat()}
        with self.assertRaises(review.ReviewError):
            timed.confirm([ROOT], MAPPINGS, self.store, invalid, NOW,
                          io.StringIO("APPROVE CURRENT IDEAS\n"), io.StringIO(), lambda: NOW)

    def test_changed_new_or_remapped_items_require_review(self):
        changed = copy.deepcopy(ROOT)
        changed["edited"] = "2040-01-02T10:00:00Z"
        changed_map = notion_alias_map.validate_map(
            {"schema_version": 1, "mappings": [{"name": "Fictional Name", "alias": "YY"}]}, {"YY"})
        for roots, mappings, store in (([changed], MAPPINGS, self.store),
                                       ([ROOT], changed_map, self.store),
                                       ([ROOT], MAPPINGS, {"schema_version": 1, "approvals": []})):
            with self.subTest(roots=roots), self.assertRaises(review.ReviewError):
                timed.prepare(roots, mappings, store)

    def test_second_read_is_after_confirmation_and_rechecked_before_projection(self):
        grant = timed.read_consent(io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
        confirmation = timed.confirm([ROOT], MAPPINGS, self.store, grant, NOW,
                                     io.StringIO("APPROVE CURRENT IDEAS\n"), io.StringIO(), lambda: NOW)
        second = NOW + dt.timedelta(seconds=1)
        part, bindings, policy_grant = timed.verify_after_confirmation(
            [ROOT], MAPPINGS, self.store, confirmation, second, second, second, second)
        self.assertEqual(part["items"], [{"title": {"status": "available", "text": "ZZ idea"}, "url": None}])
        self.assertEqual(part["status"], "available")
        self.assertEqual(policy_grant, grant)
        self.assertEqual(list(bindings), ["/notion/ideas/items/0/title"])
        changed = copy.deepcopy(ROOT)
        changed["text"] = "Changed"
        for roots, observed in (([changed], second), ([ROOT], NOW - dt.timedelta(seconds=1))):
            with self.subTest(roots=roots), self.assertRaises(review.ReviewError):
                timed.verify_after_confirmation(
                    roots, MAPPINGS, self.store, confirmation, observed, second, second, second)

    def test_new_and_changed_items_need_explicit_current_review_and_matching_second_read(self):
        changed = copy.deepcopy(ROOT)
        changed["text"] = "Fictional Name changed idea"
        grant = timed.read_consent(io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
        output = io.StringIO()
        confirmation = timed.confirm_current([changed], MAPPINGS, grant, NOW,
                                             io.StringIO("APPROVE CURRENT IDEAS\n"), output, lambda: NOW)
        self.assertIn("ZZ changed idea", output.getvalue())
        self.assertNotIn("Fictional Name", output.getvalue())
        self.assertNotIn("changed idea", str(confirmation))
        second = NOW + dt.timedelta(seconds=1)
        part, bindings, returned_grant = timed.verify_current(
            [changed], MAPPINGS, confirmation, second, second, second, second)
        self.assertEqual(part["items"][0]["title"]["text"], "ZZ changed idea")
        self.assertEqual(returned_grant, grant)
        self.assertEqual(len(bindings), 1)
        for roots, mappings in (([ROOT], MAPPINGS),
                                ([changed, ROOT], MAPPINGS),
                                ([changed], ())):
            with self.subTest(roots=roots, mappings=mappings), self.assertRaises(review.ReviewError):
                timed.verify_current(roots, mappings, confirmation, second, second, second, second)
        self.assertIsNone(timed.confirm_current(
            [changed], MAPPINGS, grant, NOW, io.StringIO("no\n"), io.StringIO(), lambda: NOW))

    def test_existing_approval_path_does_not_accept_missing_store(self):
        grant = timed.read_consent(io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
        with self.assertRaises(review.ReviewError):
            timed.confirm([ROOT], MAPPINGS, None, grant, NOW,
                          io.StringIO("APPROVE CURRENT IDEAS\n"), io.StringIO(), lambda: NOW)

    def test_two_reads_are_surrounded_by_consent_and_durable_confirmation(self):
        events = []

        class FakeReader:
            def __init__(self, token, opener, include_ideas):
                self.assert_scope = (token, opener, include_ideas)

            def blocks(self, page):
                self.assert_scope += (page,)
                events.append("read")
                return [copy.deepcopy(ROOT)]

        with patch.object(content, "Reader", FakeReader):
            result = timed.two_read_current(
                "fictional-token", object(), lambda: MAPPINGS,
                lambda grant: events.append("grant"),
                lambda confirmation: events.append("confirmation"),
                io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO(), lambda: NOW)
        self.assertEqual(events, ["grant", "read", "confirmation", "read"])
        self.assertEqual(result[0], [ROOT])

    def test_two_read_workflow_fails_closed_before_request_or_on_changed_source(self):
        events = []
        changed = {**ROOT, "text": "Changed idea"}

        class FakeReader:
            def __init__(self, *args, **kwargs):
                pass

            def blocks(self, page):
                events.append("read")
                return [ROOT if events.count("read") == 1 else changed]

        with patch.object(content, "Reader", FakeReader):
            with self.assertRaises(review.ReviewError):
                timed.two_read_current("fictional-token", object(), lambda: MAPPINGS,
                                       lambda grant: events.append("grant"), lambda record: None,
                                       io.StringIO("no\n"), io.StringIO(), lambda: NOW)
            self.assertEqual(events, [])

            def fail_grant(grant):
                raise OSError("fictional persistence failure")

            with self.assertRaises(OSError):
                timed.two_read_current("fictional-token", object(), lambda: MAPPINGS,
                                       fail_grant, lambda record: None,
                                       io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: NOW)
            self.assertEqual(events, [])

            def fail_confirmation(confirmation):
                raise OSError("fictional persistence failure")

            with self.assertRaises(OSError):
                timed.two_read_current("fictional-token", object(), lambda: MAPPINGS,
                                       lambda grant: events.append("grant"), fail_confirmation,
                                       io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"),
                                       io.StringIO(), lambda: NOW)
            self.assertEqual(events, ["grant", "read"])
            events.clear()
            with self.assertRaises(review.ReviewError):
                timed.two_read_current("fictional-token", object(), lambda: MAPPINGS,
                                       lambda grant: events.append("grant"), lambda record: None,
                                       io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"),
                                       io.StringIO(), lambda: NOW)
            self.assertEqual(events, ["grant", "read", "read"])


if __name__ == "__main__":
    unittest.main()
