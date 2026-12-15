"""Fictional-only private Overview v2 tests."""
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import overview_private

TIME = "2040-01-15T12:00:00+00:00"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class PrivateOverviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for folder in ("challenges", "improvements", "state", "context/discovery-calls", "team", "reports"):
            (self.root / folder).mkdir(parents=True, exist_ok=True)
        self.put("challenges/01-fake.md", """---
id: CH-01
status: open
horizon: now
focus: [automation]
people: [SECRETALIAS]
---
# Challenge 01 — Fictional plan
## Roadmap
| ID | Step | Owner | Depends on | Status | Ticket | Card |
| --- | --- | --- | --- | --- | --- | --- |
| CH-01.1 | Fictional action <script> | SECRETALIAS | — | doing | — | SECRET CARD |
| CH-01.2 | Unreviewed SECRET | SECRETALIAS | — | next | — | — |
| CH-01.3 | Completed SECRET | SECRETALIAS | — | done | — | — |
""")
        self.put("state/now.md", "## Upcoming\n- Fictional dated item 2040-02-01\n## Other\n")
        self.put("context/leadership-direction.md", "# Leadership\n### 2040-01-10 — Fictional leadership\n")
        self.put("context/industry-signals.md", "# Signals\n### 2040-01-11 — Unreviewed SECRET signal\n")
        self.put("context/discovery-calls/2040-01-09-fake.md",
                 "---\ndate: 2040-01-09\n---\n# 2040-01-09 - Fictional conversation\n")
        self.put("team/secret.md", "SECRET TEAM EVIDENCE")
        self.put("reports/notion-snapshot.json", "SECRET SNAPSHOT")
        self.approved = {"CH-01:title": digest("Fictional plan"),
                         "CH-01:step:1": digest("Fictional action <script>"),
                         "upcoming:0": digest("Fictional dated item 2040-02-01"),
                         "leadership:0": digest("Fictional leadership"),
                         "conversation:0": digest("Fictional conversation")}

    def put(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def test_exact_fictional_fixture_and_no_unreviewed_content(self):
        approval_fixture = Path(__file__).parent / "fixtures" / "overview-approvals-fictional-v1.json"
        self.assertEqual(overview_private.approvals_from_file(approval_fixture), self.approved)
        model = overview_private.build(self.root, self.approved, TIME)
        fixture = Path(__file__).parent / "fixtures" / "overview-private-v2.json"
        self.assertEqual(model, json.loads(fixture.read_text(encoding="utf-8")))
        for text in ("SECRET", "SECRETALIAS", "team/", "snapshot"):
            self.assertNotIn(text, json.dumps(model))
        self.assertEqual(model["plan"]["items"][0]["next_step_id"], "CH-01.1")
        self.assertEqual(model["plan"]["items"][0]["steps"][1]["description"]["status"], "pending")
        self.assertEqual(model["notion"]["status"], "unavailable")

    def test_no_approvals_or_changed_text_fails_closed(self):
        model = overview_private.build(self.root, {}, TIME)
        self.assertEqual(model["plan"]["items"][0]["title"], {"status": "pending", "text": None})
        self.assertEqual(model["upcoming"]["items"][0]["text"]["status"], "pending")
        self.put("challenges/01-fake.md", (self.root / "challenges/01-fake.md").read_text(
            encoding="utf-8").replace("Fictional plan", "Changed plan"))
        row = overview_private.build(self.root, self.approved, TIME)["plan"]["items"][0]
        self.assertEqual(row["title"], {"status": "pending", "text": None})
        self.assertEqual(row["steps"][0]["description"]["status"], "available")

    def test_control_characters_and_long_strings_are_not_exported_even_if_approved(self):
        for text in ("Fictional\u202eaction", "a" * 301):
            with self.subTest(text=text):
                result = overview_private.reviewed_text("CH-01:title", text, {"CH-01:title": digest(text)})
                self.assertEqual(result, {"status": "unavailable", "text": None})
        valid = "x" * 300
        self.assertEqual(overview_private.reviewed_text("CH-01:title", valid, {"CH-01:title": digest(valid)})["status"],
                         "available")

    def test_completed_and_legacy_records_do_not_enter_plan(self):
        self.put("improvements/02-fake.md",
                 "---\nid: IMP-02\nstatus: done\nhorizon: none\n---\n# Completed\n")
        self.put("improvements/03-fake.md",
                 "---\nid: IMP-03\nstatus: legacy\nhorizon: legacy\n---\n# Legacy\n")
        self.assertEqual([x["id"] for x in overview_private.build(self.root, {}, TIME)["plan"]["items"]], ["CH-01"])

    def test_bad_or_excessive_local_sources_fail_closed(self):
        self.put("challenges/02-fake.md", "---\nid: CH-01\nstatus: open\nhorizon: now\n---\n# Duplicate\n")
        self.assertEqual(overview_private.build(self.root, {}, TIME)["plan"]["status"], "error")
        (self.root / "challenges/02-fake.md").unlink()
        self.put("state/now.md", "## Upcoming\n" + "".join("- Item\n" for _ in range(201)))
        self.assertEqual(overview_private.build(self.root, {}, TIME)["upcoming"]["status"], "error")

    def test_independent_failures_and_missing_roadmap(self):
        (self.root / "state/now.md").unlink()
        self.put("challenges/01-fake.md", "---\nid: CH-01\nstatus: open\nhorizon: now\n---\n# Fictional\n")
        model = overview_private.build(self.root, {}, TIME)
        self.assertEqual(model["upcoming"]["status"], "error")
        self.assertIsNone(model["upcoming"]["items"])
        self.assertEqual(model["signals"]["status"], "available")
        self.assertEqual(model["plan"]["items"][0]["roadmap_status"], "unavailable")
        self.assertIsNone(model["plan"]["items"][0]["steps"])

    def test_validator_rejects_unsafe_shapes_and_false_coverage(self):
        base = overview_private.build(self.root, self.approved, TIME)
        edits = [
            lambda x: x.update(audience="public"),
            lambda x: x["plan"]["items"][0].update(owner="SECRET"),
            lambda x: x["plan"]["items"][0]["title"].update(text="<script>\u202e"),
            lambda x: x["plan"]["items"][0].update(next_step_id="CH-01.2"),
            lambda x: x["notion"].update(status="available"),
            lambda x: x.update(links=["javascript:bad"]),
            lambda x: x["upcoming"].update(items=None),
        ]
        for edit in edits:
            model = copy.deepcopy(base)
            edit(model)
            with self.assertRaises(ValueError):
                overview_private.validate(model)

    def test_cli_with_fictional_approvals_and_no_approval(self):
        path = self.root / "approvals.json"
        path.write_text(json.dumps({"schema_version": 1, "fields": self.approved}), encoding="utf-8")
        cmd = [sys.executable, str(Path(overview_private.__file__)), "--root", str(self.root)]
        for args, status in (([], "pending"), (["--approvals", str(path)], "available")):
            result = subprocess.run(cmd + args, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["plan"]["items"][0]["title"]["status"], status)
        path.write_text('{"schema_version":1,"fields":{"bad":"oops"}}', encoding="utf-8")
        result = subprocess.run(cmd + ["--approvals", str(path)], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
