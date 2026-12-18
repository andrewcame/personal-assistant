"""Offline tests for cached-only fallback and exact-approved To Do refresh."""
import copy
import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notion_alias_map as aliases
import notion_content_import as content
import notion_local_review as review
import notion_snapshot_refresh as refresh
from test_notion_content_import import CARD_A, CARD_B, MAP, Opener, card


class SnapshotRefreshTests(unittest.TestCase):
    def setUp(self):
        self.cached = {
            "schema_version": 1, "status": "complete", "to_do_scope": "open",
            "cards": [], "ideas_status": "read",
            "ideas": [{"id": "11111111-1111-1111-1111-111111111111",
                       "review_status": "approved", "content": {"text": "Saved idea"}}],
        }
        source = content.card_data(card(CARD_A, ["BLOCKED"]))
        record = content.record_for("todo_card", CARD_A, source,
                                    content.transform(source, MAP), MAP)
        self.store = {"schema_version": 1,
                      "approvals": [{**record, "attestation": review.ATTESTATION}]}
        self.map_path = Path("fictional-map")
        self.approval_path = Path("fictional-approvals")
        self.clock = lambda: dt.datetime(2040, 1, 1, tzinfo=dt.timezone.utc)
        self.patches = [
            patch.object(aliases, "load_map", return_value=MAP),
            patch.object(review, "load_approval_store", side_effect=lambda *args: review.validate_store(self.store)),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def run_refresh(self, token, opener):
        return refresh.refresh_or_saved(self.cached, token, opener, self.map_path,
                                        self.approval_path, {"ZZ"}, clock=self.clock)

    def test_missing_token_keeps_saved_inventory_without_opening_source(self):
        opener = Opener()
        inventory, state = self.run_refresh("", opener)
        self.assertIs(inventory, self.cached)
        self.assertEqual(state, {"status": "auth_required", "observed_at": None})
        self.assertEqual(opener.requests, [])

    def test_refresh_uses_exact_approval_without_fetching_bodies_or_ideas(self):
        opener = Opener()
        inventory, state = self.run_refresh("fictional-token", opener)
        self.assertEqual(state, {"status": "refreshed", "observed_at": "2040-01-01T00:00:00+00:00"})
        self.assertEqual(inventory["status"], "partial_review_pending")
        self.assertEqual([row["review_status"] for row in inventory["cards"]], ["approved", "pending"])
        self.assertIsNone(inventory["cards"][1]["content"])
        self.assertEqual(inventory["ideas"], self.cached["ideas"])
        self.assertEqual(self.cached["cards"], [])
        self.assertEqual([request.get_method() for request in opener.requests], ["GET", "POST", "POST"])
        self.assertTrue(all("/blocks/" not in urlsplit(request.full_url).path for request in opener.requests))
        self.assertNotIn("Fictional Person", json.dumps(inventory))
        self.assertNotIn("fictional-token", json.dumps(inventory))

    def test_changed_source_becomes_pending_even_if_saved_title_was_approved(self):
        changed = copy.deepcopy(self.store)
        changed["approvals"][0]["original_hash"] = "0" * 64
        self.store = changed
        inventory, state = self.run_refresh("fictional-token", Opener())
        self.assertEqual(state["status"], "refreshed")
        self.assertEqual([row["review_status"] for row in inventory["cards"]], ["pending", "pending"])
        self.assertTrue(all(row["content"] is None for row in inventory["cards"]))

    def test_incomplete_response_preserves_cache_without_error_or_secret_leak(self):
        inventory, state = self.run_refresh("fictional-token", Opener(incomplete=True))
        self.assertIs(inventory, self.cached)
        self.assertEqual(state, {"status": "invalid_source", "observed_at": None})
        self.assertNotIn("fictional-token", json.dumps(state))

    def test_authentication_and_network_failures_return_only_safe_status(self):
        class BadOpener:
            def __init__(self, error):
                self.error = error

            def open(self, request, timeout):
                raise self.error

        for error, expected in (
            (HTTPError("https://example.invalid/fictional-token", 401,
                       "fictional-token", {}, None), "auth_expired"),
            (URLError("fictional-token"), "source_unavailable"),
        ):
            inventory, state = self.run_refresh("fictional-token", BadOpener(error))
            self.assertIs(inventory, self.cached)
            self.assertEqual(state, {"status": expected, "observed_at": None})
            self.assertNotIn("fictional-token", json.dumps(state))

    def test_mapping_change_aborts_without_changing_cache(self):
        different = (("Another fictional person", "ZZ"),)
        with patch.object(aliases, "load_map", side_effect=[MAP, MAP, MAP, different]):
            inventory, state = self.run_refresh("fictional-token", Opener())
        self.assertIs(inventory, self.cached)
        self.assertEqual(state, {"status": "configuration_error", "observed_at": None})


if __name__ == "__main__":
    unittest.main()
