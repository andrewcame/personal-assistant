"""Fictional tests for the reviewed Notion Overview projection."""
import copy
import datetime as dt
import hashlib
import io
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import overview_notion
import notion_content_import
import notion_local_review
import notion_timed_ideas

FIXTURE = Path(__file__).parent / "fixtures" / "overview-private-v2.json"
TIME = "2040-01-15T11:00:00+00:00"


class ReviewedNotionTests(unittest.TestCase):
    def setUp(self):
        self.v2 = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.inventory = {
            "schema_version": 1, "status": "partial_review_pending", "to_do_scope": "open",
            "cards": [
                {"review_status": "approved", "content": {
                    "title": "Fictional <script> task", "records": ["SECRET"],
                    "status": "Example", "edited": TIME}, "description": {"content": "SECRET"}},
                {"review_status": "pending", "content": None, "id": "PRIVATE-ID"},
            ],
            "ideas": [{"review_status": "approved", "content": {"text": "PRIVATE IDEA"}}],
        }
        self.observation = {"status": "available", "attempted_at": TIME, "observed_at": TIME,
                            "freshness": "unknown"}
        self.policy = {"input_mode": "reviewed-private-v3",
                       "text_sha256": {key: hashlib.sha256(value.encode("utf-8")).hexdigest()
                                       for key, value in {
                                           "/notion/todo/items/0/title": "Fictional <script> task",
                                           "/plan/items/0/title": "Fictional plan",
                                           "/plan/items/0/steps/0/description": "Fictional action <script>",
                                           "/upcoming/items/0/text": "Fictional dated item 2040-02-01",
                                           "/signals/items/0/title": "Fictional leadership",
                                           "/signals/items/2/title": "Fictional conversation",
                                       }.items()},
                       "url_sha256": {}, "ideas_bulk_approval": None}

    def test_only_approved_bound_titles_are_projected(self):
        result = overview_notion.project(self.v2, self.inventory, self.observation, self.policy)
        self.assertEqual(result["schema_version"], 3)
        self.assertEqual(result["notion"]["todo"]["status"], "partial")
        self.assertEqual(result["notion"]["todo"]["items"][1]["title"]["status"], "pending")
        self.assertEqual(result["notion"]["ideas"]["status"], "deferred")
        output = json.dumps(result)
        for value in ("SECRET", "PRIVATE IDEA", "PRIVATE-ID"):
            self.assertNotIn(value, output)
        self.assertEqual(result["notion"]["todo"]["freshness"], "unknown")

    def test_unbound_text_and_untrusted_or_future_observations_fail_closed(self):
        for mutation in (
            lambda x: x["policy"]["text_sha256"].clear(),
            lambda x: x["policy"]["text_sha256"].update({"/extra": "0" * 64}),
            lambda x: x["inventory"]["cards"][1].update(content={"title": "SECRET"}),
            lambda x: x["observation"].update(observed_at="2050-01-01T00:00:00Z"),
            lambda x: x["policy"].update(ideas_bulk_approval={"approved_at": TIME, "expires_at": TIME}),
        ):
            state = {"v2": copy.deepcopy(self.v2), "inventory": copy.deepcopy(self.inventory),
                     "observation": copy.deepcopy(self.observation), "policy": copy.deepcopy(self.policy)}
            mutation(state)
            with self.subTest(state=state), self.assertRaises(ValueError):
                overview_notion.project(**state)

    def test_explicit_unavailable_and_failed_states_never_invent_observations(self):
        policy = copy.deepcopy(self.policy)
        del policy["text_sha256"]["/notion/todo/items/0/title"]
        for status, attempted in (("not_read", None), ("deferred", None),
                                  ("unavailable", None), ("failed", TIME)):
            observation = {"status": status, "attempted_at": attempted,
                           "observed_at": None, "freshness": "missing"}
            result = overview_notion.project(self.v2, None, observation, policy)["notion"]["todo"]
            self.assertEqual(result["status"], status)
            self.assertIsNone(result["items"])
        retained = {**self.observation, "status": "failed", "freshness": "stale"}
        todo = overview_notion.project(self.v2, self.inventory, retained, self.policy)["notion"]["todo"]
        self.assertEqual((todo["status"], todo["observed_at"], todo["freshness"]), ("failed", TIME, "stale"))

    def test_observation_cannot_postdate_attempt_and_must_be_explicit(self):
        for observation in (
            {"status": "available", "attempted_at": TIME, "observed_at": "2040-01-15T11:30:00+00:00",
             "freshness": "unknown"},
            {"status": "available", "attempted_at": TIME, "observed_at": TIME, "freshness": "fresh"},
            {"status": "failed", "attempted_at": TIME, "observed_at": None, "freshness": "missing"},
        ):
            with self.subTest(observation=observation), self.assertRaises(ValueError):
                overview_notion.project(self.v2, self.inventory, observation, self.policy)

    def test_ideas_are_deferred_even_with_a_90_day_window(self):
        policy = copy.deepcopy(self.policy)
        policy["ideas_bulk_approval"] = {"approved_at": "2040-01-15T00:00:00+00:00",
                                         "expires_at": "2040-04-14T00:00:00+00:00"}
        with self.assertRaises(ValueError):
            overview_notion.project(self.v2, self.inventory, self.observation, policy)

    def test_todo_policy_requires_exact_trusted_item_approval(self):
        item_id = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        self.inventory["cards"][0]["id"] = item_id
        self.inventory["cards"][1]["id"] = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        mapping = "a" * 64
        record = {"kind": "todo_card", "item_id": item_id, "original_hash": "b" * 64,
                  "sanitized_hash": notion_local_review.digest(
                      notion_content_import.encoded(self.inventory["cards"][0]["content"])),
                  "mapping_revision": mapping, "attestation": notion_local_review.ATTESTATION}
        store = {"schema_version": 1, "approvals": [record]}
        local = {key: value for key, value in self.policy["text_sha256"].items()
                 if not key.startswith("/notion/")}
        policy = overview_notion.todo_policy(self.v2, self.inventory, store, mapping, local)
        self.assertEqual(policy, self.policy)
        for edit in (
            lambda x: x["store"]["approvals"].clear(),
            lambda x: x["store"]["approvals"][0].update(mapping_revision="c" * 64),
            lambda x: x["inventory"]["cards"][0]["content"].update(title="Changed"),
            lambda x: x["inventory"]["cards"][1].update(content={"title": "private"}),
            lambda x: x["local"].update({"/notion/todo/items/0/title": "0" * 64}),
        ):
            state = {"store": copy.deepcopy(store), "inventory": copy.deepcopy(self.inventory),
                     "local": copy.deepcopy(local)}
            edit(state)
            with self.subTest(state=state), self.assertRaises((ValueError, notion_local_review.ReviewError)):
                overview_notion.todo_policy(self.v2, state["inventory"], state["store"], mapping, state["local"])

    def test_local_snapshot_projects_only_exact_approved_titles_without_observation(self):
        todo_id = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        idea_id = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        todo = {"title": "Fictional saved task", "status": "Example",
                "description": "Unapproved description", "records": ["PRIVATE-TAG"]}
        idea = {"text": "Fictional saved idea", "children": [{"text": "Unapproved detail"}]}
        mapping = "a" * 64
        store = {"schema_version": 1, "approvals": [
            {"kind": "todo_card", "item_id": todo_id, "original_hash": "b" * 64,
             "sanitized_hash": notion_local_review.digest(notion_content_import.encoded(todo)),
             "mapping_revision": mapping, "attestation": notion_local_review.ATTESTATION},
            {"kind": "idea_group", "item_id": idea_id, "original_hash": "c" * 64,
             "sanitized_hash": notion_local_review.digest(notion_content_import.encoded(idea)),
             "mapping_revision": mapping, "attestation": notion_local_review.BULK_ATTESTATION},
        ]}
        inventory = {
            "schema_version": 1, "status": "complete", "to_do_scope": "open",
            "ideas_status": "read",
            "cards": [
                {"id": todo_id, "review_status": "approved", "content": todo},
                {"id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
                 "review_status": "pending", "content": None},
            ],
            "ideas": [{"id": idea_id, "review_status": "approved", "content": idea}],
        }
        local = {key: value for key, value in self.policy["text_sha256"].items()
                 if not key.startswith("/notion/")}
        result, policy = overview_notion.project_local_snapshot(
            self.v2, inventory, store, mapping, local)

        self.assertEqual(result["schema_version"], 4)
        self.assertEqual(result["notion"]["todo"]["status"], "partial")
        self.assertIsNone(result["notion"]["todo"]["observed_at"])
        self.assertEqual(result["notion"]["todo"]["freshness"], "unknown")
        self.assertEqual(result["notion"]["todo"]["items"], [
            {"selection": "open", "title": {"status": "available", "text": "Fictional saved task"}}
        ])
        self.assertEqual(result["notion"]["ideas"], {
            "status": "partial", "observed_at": None, "freshness": "unknown",
            "items": [{"title": {"status": "available", "text": "Fictional saved idea"}}],
        })
        self.assertEqual(policy["input_mode"], "reviewed-private-snapshot-v4")
        self.assertNotIn("url_sha256", policy)
        self.assertEqual(policy["text_sha256"]["/notion/todo/items/0/title"],
                         hashlib.sha256(b"Fictional saved task").hexdigest())
        self.assertEqual(policy["text_sha256"]["/notion/ideas/items/0/title"],
                         hashlib.sha256(b"Fictional saved idea").hexdigest())
        serialized = json.dumps(result)
        for value in ("Unapproved description", "Unapproved detail", "PRIVATE-TAG",
                      todo_id, idea_id, "PRIVATE-ID"):
            self.assertNotIn(value, serialized)

    def test_local_snapshot_withholds_changed_content_and_requires_ideas_bulk_attestation(self):
        todo_id = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        idea_id = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        todo = {"title": "Changed task"}
        idea = {"text": "Changed idea"}
        mapping = "a" * 64
        store = {"schema_version": 1, "approvals": [
            {"kind": "todo_card", "item_id": todo_id, "original_hash": "b" * 64,
             "sanitized_hash": notion_local_review.digest(
                 notion_content_import.encoded({"title": "Previously approved task"})),
             "mapping_revision": mapping, "attestation": notion_local_review.ATTESTATION},
            {"kind": "idea_group", "item_id": idea_id, "original_hash": "c" * 64,
             "sanitized_hash": notion_local_review.digest(notion_content_import.encoded(idea)),
             "mapping_revision": mapping, "attestation": notion_local_review.ATTESTATION},
        ]}
        inventory = {
            "schema_version": 1, "status": "complete", "to_do_scope": "open",
            "ideas_status": "read",
            "cards": [{"id": todo_id, "review_status": "approved", "content": todo}],
            "ideas": [{"id": idea_id, "review_status": "approved", "content": idea}],
        }
        local = {key: value for key, value in self.policy["text_sha256"].items()
                 if not key.startswith("/notion/")}
        result, policy = overview_notion.project_local_snapshot(
            self.v2, inventory, store, mapping, local)

        self.assertEqual(result["notion"]["todo"]["items"], [])
        self.assertEqual(result["notion"]["ideas"]["status"], "deferred")
        self.assertIsNone(result["notion"]["ideas"]["items"])
        self.assertFalse(any(pointer.startswith("/notion/") for pointer in policy["text_sha256"]))

    def test_local_snapshot_keeps_bulk_approved_ideas_and_omits_individual_only(self):
        bulk_id = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        individual_id = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        bulk_content = {"text": "Fictional bulk-approved idea", "children": []}
        individual_content = {"text": "Fictional individual-only idea", "children": []}
        mapping = "a" * 64
        store = {"schema_version": 1, "approvals": [
            {"kind": "idea_group", "item_id": bulk_id, "original_hash": "b" * 64,
             "sanitized_hash": notion_local_review.digest(
                 notion_content_import.encoded(bulk_content)),
             "mapping_revision": mapping, "attestation": notion_local_review.BULK_ATTESTATION},
            {"kind": "idea_group", "item_id": individual_id, "original_hash": "c" * 64,
             "sanitized_hash": notion_local_review.digest(
                 notion_content_import.encoded(individual_content)),
             "mapping_revision": mapping, "attestation": notion_local_review.ATTESTATION},
        ]}
        inventory = {
            "schema_version": 1, "status": "complete", "to_do_scope": "open",
            "ideas_status": "read", "cards": [],
            "ideas": [
                {"id": bulk_id, "review_status": "approved", "content": bulk_content},
                {"id": individual_id, "review_status": "approved", "content": individual_content},
            ],
        }
        local = {key: value for key, value in self.policy["text_sha256"].items()
                 if not key.startswith("/notion/")}
        result, policy = overview_notion.project_local_snapshot(
            self.v2, inventory, store, mapping, local)
        ideas = result["notion"]["ideas"]
        self.assertEqual(ideas["status"], "partial")
        self.assertEqual(ideas["items"], [
            {"title": {"status": "available", "text": "Fictional bulk-approved idea"}}
        ])
        self.assertNotIn("Fictional individual-only idea", json.dumps(result))
        self.assertIn("/notion/ideas/items/0/title", policy["text_sha256"])

    def test_explicit_current_ideas_confirmation_is_required_for_v3_projection(self):
        zone = dt.timezone.utc
        grant_time = dt.datetime(2040, 1, 15, 10, tzinfo=zone)
        first = dt.datetime(2040, 1, 15, 11, tzinfo=zone)
        second = dt.datetime(2040, 1, 15, 11, 30, tzinfo=zone)
        generated = dt.datetime(2040, 1, 15, 12, tzinfo=zone)
        root = {"id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "type": "paragraph",
                "edited": TIME, "text": "Fictional idea", "children": []}
        grant = notion_timed_ideas.read_consent(
            io.StringIO("READ IDEAS\n"), io.StringIO(), lambda: grant_time)
        confirmation = notion_timed_ideas.confirm_current(
            [root], (), grant, first, io.StringIO("APPROVE CURRENT IDEAS\n"),
            io.StringIO(), lambda: first)
        payload, policy = overview_notion.project_with_current_ideas(
            self.v2, self.inventory, self.observation, self.policy, [root], (),
            confirmation, second, second, generated)
        self.assertEqual(payload["notion"]["ideas"]["items"],
                         [{"title": {"status": "available", "text": "Fictional idea"}, "url": None}])
        self.assertEqual(policy["ideas_bulk_approval"], grant)
        self.assertEqual(policy["text_sha256"]["/notion/ideas/items/0/title"],
                         hashlib.sha256(b"Fictional idea").hexdigest())
        self.assertEqual(self.policy["ideas_bulk_approval"], None)
        changed = {**root, "text": "Changed idea"}
        with self.assertRaises(notion_local_review.ReviewError):
            overview_notion.project_with_current_ideas(
                self.v2, self.inventory, self.observation, self.policy, [changed], (),
                confirmation, second, second, generated)


if __name__ == "__main__":
    unittest.main()
