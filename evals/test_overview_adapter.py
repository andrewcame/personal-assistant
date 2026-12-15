"""Fictional, offline Overview view-model contract tests."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import overview_adapter

TIME = "2040-01-15T12:00:00+00:00"


class OverviewTests(unittest.TestCase):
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
people: [SECRETALIAS]
---
# <script>SECRET TOKEN</script>
""")
        self.put("improvements/02-fake.md", """---
id: IMP-02
status: in-progress
horizon: next
---
# Fictional record
""")
        self.put("state/now.md", "# Now\n## Upcoming\n- SECRETALIAS 2040-02-01 <img onerror=x>\n## Decisions\n")
        self.put("context/leadership-direction.md", "# Leadership\n### 2040-01-10 SECRETALIAS\n")
        self.put("context/industry-signals.md", "# Industry\n### 2040-01-11 SECRET TOKEN\n")
        self.put("context/discovery-calls/2040-01-09-fake.md", "---\ndate: 2040-01-09\n---\nSECRET\n")
        self.put("team/secret.md", "SECRET TEAM PROFILE")
        self.put("reports/notion-snapshot.json", "SECRET LIVE DATA")

    def put(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def test_exact_fictional_contract(self):
        actual = overview_adapter.build(self.root, TIME)
        fixture = Path(__file__).parent / "fixtures" / "overview-v1.json"
        self.assertEqual(actual, json.loads(fixture.read_text(encoding="utf-8")))
        for secret in ("SECRET", "<script", "<img", "token", "team/", "notion-snapshot"):
            self.assertNotIn(secret, json.dumps(actual))

    def test_unknown_is_not_empty_and_partial_sources_fail_closed(self):
        (self.root / "state" / "now.md").unlink()
        self.put("improvements/02-fake.md", "---\nid: IMP-02\nstatus: invalid\nhorizon: now\n---\n")
        sections = overview_adapter.build(self.root, TIME)["sections"]
        for name in ("focus", "todo", "ideas"):
            self.assertEqual(sections[name]["status"], "unavailable")
            self.assertIsNone(sections[name]["items"])
        for name in ("plan", "dates"):
            self.assertEqual(sections[name]["status"], "error")
            self.assertIsNone(sections[name]["items"])
        self.assertEqual(sections["signals"]["status"], "available")

    def test_empty_available_sources_are_not_unavailable(self):
        (self.root / "challenges" / "01-fake.md").unlink()
        (self.root / "improvements" / "02-fake.md").unlink()
        self.put("state/now.md", "## Upcoming\n## Decisions\n")
        sections = overview_adapter.build(self.root, TIME)["sections"]
        for name in ("plan", "dates"):
            self.assertEqual((sections[name]["status"], sections[name]["items"]), ("available", []))
            self.assertEqual(sections[name]["freshness"], "unknown")

    def test_arbitrary_text_and_links_cannot_escape_into_model(self):
        self.put("challenges/01-fake.md", """---
id: CH-01
status: open
horizon: now
link: javascript:alert(1)
---
# https://user:password@example.test/?secret=1
""")
        model = overview_adapter.build(self.root, TIME)
        payload = json.dumps(model)
        for text in ("javascript:", "password", "example.test", "SECRET"):
            self.assertNotIn(text, payload)
        for section in model["sections"].values():
            for provenance in section["provenance"]:
                href = provenance["href"]
                if href is not None:
                    self.assertFalse(href.startswith(("/", "\\")))
                    self.assertNotIn("..", href)
                    self.assertNotIn(":", href)

    def test_strict_validator_rejects_untrusted_or_inconsistent_payloads(self):
        baseline = overview_adapter.build(self.root, TIME)
        alterations = [
            ("unknown section", lambda x: x["sections"].update(extra={})),
            ("title", lambda x: x["sections"]["plan"]["items"][0].update(title="<script>")),
            ("unsafe link", lambda x: x["sections"]["plan"]["provenance"][0].update(href="javascript:bad")),
            ("false empty notion", lambda x: x["sections"]["todo"].update(status="available", items=[])),
            ("identity", lambda x: x["sections"]["plan"]["items"][0].update(owner="SECRETALIAS")),
            ("invalid date", lambda x: x["sections"]["dates"]["items"][0].update(date="2040-02-31")),
            ("bad status", lambda x: x["sections"]["plan"]["items"][0].update(record_status="done")),
            ("bad source count", lambda x: x["sections"]["signals"]["items"][0].update(count=True)),
        ]
        for label, alter in alterations:
            with self.subTest(label=label):
                model = copy.deepcopy(baseline)
                alter(model)
                with self.assertRaises(ValueError):
                    overview_adapter.validate(model)

    def test_invalid_source_dates_are_errors(self):
        self.put("state/now.md", "## Upcoming\n- 2040-02-31\n")
        self.assertEqual(overview_adapter.build(self.root, TIME)["sections"]["dates"]["status"], "error")

    def test_cli_prints_valid_model_and_reports_local_errors(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "overview_adapter.py"
        command = [sys.executable, str(script), "--root", str(self.root)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        model = json.loads(result.stdout)
        overview_adapter.validate(model)
        self.assertEqual(model["sections"]["focus"]["status"], "unavailable")
        (self.root / "state" / "now.md").unlink()
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["sections"]["dates"]["status"], "error")


if __name__ == "__main__":
    unittest.main()
