"""Offline parity checks for the retained CLI and dashboard data contracts.

All records, people, cards, and dates below are fictional. Tests use an
isolated temporary root and never read the live Notion snapshot or profiles.
Run with: python -m unittest discover -s evals -p "test_*.py"
"""

import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check
import people_report
import report


class RetainedBaseline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.today = dt.date(2040, 1, 15)
        for module in (check, report, people_report):
            root_patch = patch.object(module, "ROOT", self.root)
            root_patch.start()
            self.addCleanup(root_patch.stop)
        for module in (check, report):
            date_patch = patch.object(module, "TODAY", self.today)
            date_patch.start()
            self.addCleanup(date_patch.stop)
        aliases = patch.object(report, "PERMANENT_TEAM", ["ZZ"])
        aliases.start()
        self.addCleanup(aliases.stop)

        self.put("context/_taxonomy.md", """\
| M1 | Fictional mission |
| P1 | Fictional pillar | M1 |
| JD-01 | Role | Fictional responsibility |
| G1 | Fictional goal |
| V-DETAIL | Detail |
""")
        self.put("context/people.md", "| Alias | Role |\n| AC | Owner |\n| ZZ | Team |\n")
        self.put("context/discovery-calls/README.md", "# Calls\n")
        self.put("context/my-role/horizons.md", """\
## Driving Theme
**Fictional theme (AC, 2040-01-01).** Test description.

## Now
| Outcome | Focus | Carried by | Status |
| --- | --- | --- | --- |
| First | automation | [One](../../improvements/01-first.md) | Active |
## Next
| Outcome | Focus | Carried by | Status |
| --- | --- | --- | --- |
| Second | people | [Two](../../improvements/02-second.md) | Taskless |
## Later
""")
        self.put("state/now.md", """\
# Now
**Updated:** 2040-01-10
## Upcoming
- IMP-01 Fictional work — A dated item
- General — A general item
## Recent Decisions
- Not part of Upcoming
""")
        self.put("context/leadership-direction.md", "# Leadership\n")
        self.put("context/industry-signals.md", "# Signals\n")
        self.put("context/qa-health-summary.md", "Last updated: 2040-01-10\n")
        self.put("achievements/2040.md", """\
### 2040-01-02 - Fictional outcome

**Tags:** P1, JD-01, IMP-01

- Fictional evidence.
""")
        self.put("team/zz.md", """\
| Current role and level | Fictional role |
| Profile last reviewed | 2040-01-10 |
| ZZ-O1 | Fictional objective | yes | active |

## Year-End Evidence (2040)
### WHAT
- 2040 — ZZ-O1 — self — Fictional evidence.
### HOW
- 2040 — V-DETAIL — manager — Fictional behaviour.
""")
        self.put("improvements/01-first.md", """\
---
id: IMP-01
tag: Fictional one
status: in-progress
horizon: now
updated: 2040-01-10
pillars: [P1]
focus: [automation]
jd: [JD-01]
goals: [G1]
links: [IMP-02]
people: [AC]
---
# Improvement 01 — First
## Roadmap
| ID | Step | Owner | Depends on | Status | Ticket | Card |
| --- | --- | --- | --- | --- | --- | --- |
| IMP-01.1 | Fictional task | AC | — | doing | TEST-1 | Fictional card |
| IMP-01.2 | Later task | AC | IMP-01.1 | later | — | — |
## Status
**Next action:** Fictional task.
""")
        self.put("improvements/02-second.md", """\
---
id: IMP-02
tag: Fictional two
status: in-progress
horizon: next
updated: 2040-01-10
pillars: [P1]
focus: [people]
jd: [JD-01]
goals: []
links: []
people: []
---
# Improvement 02 — Second
## Roadmap
| ID | Step | Owner | Depends on | Status | Card |
| --- | --- | --- | --- | --- | --- |
## Status
**Next action:** None. No current work is confirmed.
""")
        self.put("challenges/README.md", "# Challenges\n")
        self.put("improvements/README.md", "# Improvements\n")

    def put(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def capture(self, function, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = function(*args)
        return result, output.getvalue()

    def test_validation_and_index_use_stable_references(self):
        result, output = self.capture(check.validate)
        self.assertEqual((result, output), (0, "validate: 0 error(s), 0 warning(s)\n"))
        result, output = self.capture(check.index)
        self.assertEqual(result, 0)
        self.assertIn("index: improvements/README.md (2 rows)", output)
        self.assertIn("[01](01-first.md)", check.read(self.root / "improvements" / "README.md"))
        path = self.root / "improvements" / "01-first.md"
        path.write_text(check.read(path).replace("links: [IMP-02]", "links: [IMP-99]")
                        .replace("IMP-01.1 | later", "IMP-99.1 | later"), encoding="utf-8")
        result, output = self.capture(check.validate)
        self.assertEqual(result, 1)
        self.assertIn("link 'IMP-99' does not match any record id", output)
        self.assertIn("depends on unknown 'IMP-99.1'", output)

    def test_missing_snapshot_and_explicit_no_action(self):
        data = report.build()
        self.assertIsNone(data["notion"])
        self.assertEqual(data["week"], {"focus": [], "noTodo": [], "waiting": []})
        self.assertEqual(data["records"][0]["tasks"][0]["notion"], "Unknown")
        self.assertEqual(data["horizons"], {
            "theme": "Fictional theme. Test description.",
            "themeSet": "2040-01-01",
            "themeSource": "AC",
        })
        self.assertEqual(data["now"]["upcoming"], [
            {"ref": "IMP-01", "text": "A dated item"},
            {"ref": None, "text": "A general item"},
        ])
        self.assertEqual(report.record_id("OLD-01 Retired"), "OLD-01")

        self.put("reports/notion-snapshot.json", json.dumps({"cards": []}))
        data = report.build()
        self.assertEqual(len(data["week"]["noTodo"]), 1)
        self.assertEqual(data["week"]["noTodo"][0]["id"], "IMP-01")
        self.assertIn("Fictional task", data["week"]["noTodo"][0]["issue"])
        self.assertTrue(data["records"][1]["noCurrentAction"])

    def test_invalid_snapshot_currently_has_same_shape_as_missing(self):
        self.put("reports/notion-snapshot.json", "{not valid json")
        self.assertIsNone(report.notion_snapshot())
        self.assertEqual(report.build()["records"][0]["tasks"][0]["notion"], "Unknown")

    def test_synthetic_cards_and_cli_output_shapes(self):
        snapshot = {"cards": [
            {"title": "Fictional card", "status": "To Do", "records": ["IMP-01 Fictional one"]},
            {"title": "Extra card", "status": "Backlog", "records": ["IMP-01 Fictional one"]},
        ]}
        self.put("reports/notion-snapshot.json", json.dumps(snapshot))
        data = report.build()
        self.assertEqual(data["week"]["focus"][0]["ref"], "IMP-01")
        self.assertEqual(data["week"]["noTodo"][0]["issue"], "Card not on the roadmap: Extra card")
        self.assertEqual([task["notion"] for task in data["records"][0]["tasks"]],
                         ["To Do", "", "Untracked"])
        result, output = self.capture(report.main, ["report.py", "--week"])
        self.assertEqual(result, 0)
        self.assertEqual(output, "FOCUS IMP-01: [To Do] Fictional card\n"
                         "NO-TODO IMP-01 First: Card not on the roadmap: Extra card\n"
                         "UPCOMING IMP-01: A dated item\nUPCOMING General: A general item\n")
        result, output = self.capture(report.main, ["report.py", "--tasks"])
        self.assertEqual(result, 0)
        self.assertIn("  IMP-01.1 doing (AC): Fictional task -> Notion: To Do", output)
        self.assertIn("  card untracked card (AC): Extra card -> Notion: Untracked", output)
        result, output = self.capture(report.main, ["report.py", "--json"])
        self.assertEqual(result, 0)
        self.assertEqual(set(json.loads(output)), {
            "generated", "staleDays", "now", "horizons", "records", "calls",
            "leadership", "industry", "notion", "week",
        })

    def test_completed_card_is_not_treated_as_an_open_task(self):
        snapshot = {"cards": [
            {"title": "Fictional card", "status": "Done", "records": ["IMP-01 Fictional one"]},
        ]}
        self.put("reports/notion-snapshot.json", json.dumps(snapshot))
        data = report.build()
        self.assertEqual(data["week"]["focus"], [])
        self.assertEqual(data["records"][0]["tasks"][0]["notion"], "Card done")
        self.assertIn("Card is Done but step IMP-01.1 is not",
                      data["week"]["noTodo"][0]["issue"])

    def test_flagged_cards_leave_focus_without_becoming_missing_cards(self):
        for flag, threshold, action in (("WAITING", 7, "CHASE"), ("BLOCKED", 3, "ESCALATE")):
            for days in (threshold - 1, threshold):
                with self.subTest(flag=flag, days=days):
                    self.put("reports/notion-snapshot.json", json.dumps({"cards": [{
                        "title": "Fictional card", "status": "To Do",
                        "records": ["IMP-01 Fictional one", flag],
                        "reason": "Fictional dependency",
                        "edited": (self.today - dt.timedelta(days=days)).isoformat(),
                    }]}))
                    data = report.build()
                    self.assertEqual(data["week"]["focus"], [])
                    self.assertEqual(data["week"]["noTodo"], [])
                    self.assertEqual(data["records"][0]["tasks"][0]["notion"], "To Do")
                    waiting = data["week"]["waiting"]
                    self.assertEqual(len(waiting), 1)
                    self.assertEqual((waiting[0]["id"], waiting[0]["days"],
                                      waiting[0]["stale"]), ("IMP-01", days, days >= threshold))
                    result, output = self.capture(report.main, ["report.py", "--week"])
                    self.assertEqual(result, 0)
                    suffix = f" - {action}" if days >= threshold else ""
                    self.assertIn(f"{flag} IMP-01 Fictional card: Fictional dependency "
                                  f"(last edit {days} days ago){suffix}\n", output)

    def test_waiting_snapshot_flag_missing_edit_and_completed_card(self):
        snapshot = {"cards": [
            {"title": "Fictional card", "status": "To Do",
             "records": ["IMP-01 Fictional one"], "flag": "WAITING"},
            {"title": "Finished card", "status": "Done",
             "records": ["IMP-01 Fictional one", "BLOCKED"], "edited": "2040-01-01"},
        ]}
        waiting = report.waiting_list(snapshot)
        self.assertEqual(len(waiting), 1)
        self.assertIsNone(waiting[0]["days"])
        self.assertFalse(waiting[0]["stale"])
        self.assertEqual(waiting[0]["reason"], "(no reason in description)")

    def test_people_board_contains_personal_evidence_and_team_counts(self):
        result, output = self.capture(people_report.main, ["people_report.py", "--json"])
        self.assertEqual(result, 0)
        data = json.loads(output)
        self.assertEqual(set(data), {"generated", "staleDays", "achievements", "team", "coverage"})
        self.assertEqual(data["achievements"][0]["title"], "Fictional outcome")
        self.assertEqual(data["team"][0], {
            "alias": "ZZ", "role": "Fictional role", "reviewed": "2040-01-10",
            "reviewedAge": 5, "what": 1, "how": 1, "objectives": 1,
            "selfEvidence": 1, "managerEvidence": 1, "lineManagerEvidence": 0,
        })
        self.assertEqual(data["coverage"]["pillars"][0]["achievements"], 1)
        self.assertEqual(data["coverage"]["pillars"][0]["open"], 2)

    def test_team_objective_counts_table_rows_but_not_headings(self):
        self.put("team/zz.md", """\
| Current role and level | Fictional role |
| Profile last reviewed | 2040-01-10 |

## 2040 Objectives
| ID | Objective | Agreed | Status |
| --- | --- | --- | --- |
| ZZ-O1 | Fictional table objective | 2040-01-01 | agreed |
| ZZ-O2 |  | 2040-01-01 | agreed |

### ZZ-O3 — Fictional heading objective
### ZZ-O4 - Another fictional heading objective
""")
        self.assertEqual(report.team()[0]["objectives"], 1)
        self.put("team/zz.md", """\
## 2040 Objectives
### ZZ-O1 — Fictional heading objective
### ZZ-O2 — Another fictional heading objective
""")
        self.assertEqual(report.team()[0]["objectives"], 0)
        self.assertEqual(people_report.build()["team"][0]["objectives"], 0)

    def test_missing_team_directory_or_profile_is_silently_omitted(self):
        with patch.object(report, "PERMANENT_TEAM", ["ZZ", "ZX"]):
            self.assertEqual([person["alias"] for person in report.team()], ["ZZ"])
            with patch.object(report, "ROOT", self.root / "absent-source"):
                self.assertEqual(report.team(), [])
        self.assertEqual(len(people_report.build()["team"]), 1)

    def test_missing_team_root_in_people_payload_does_not_remove_personal_data(self):
        read_team = report.team

        def absent_team_read():
            with patch.object(report, "ROOT", self.root / "absent-source"):
                return read_team()

        with patch.object(report, "team", side_effect=absent_team_read):
            result, output = self.capture(people_report.main, ["people_report.py", "--json"])
        self.assertEqual(result, 0)
        data = json.loads(output)
        self.assertEqual(data["team"], [])
        self.assertEqual(data["achievements"][0]["title"], "Fictional outcome")
        self.assertEqual(data["coverage"]["pillars"][0]["achievements"], 1)
        self.assertEqual(set(data), {"generated", "staleDays", "achievements", "team", "coverage"})

    def test_report_payloads_keep_personal_and_team_fields_separate(self):
        quality = report.build()
        people = people_report.build()
        self.assertNotIn("team", quality)
        self.assertNotIn("achievements", quality)
        self.assertEqual(set(people["team"][0]), {
            "alias", "role", "reviewed", "reviewedAge", "what", "how", "objectives",
            "selfEvidence", "managerEvidence", "lineManagerEvidence",
        })
        self.assertEqual(set(people["achievements"][0]), {"date", "title", "tags", "summary"})
        payload = json.dumps(people)
        self.assertNotIn("Fictional objective", payload)
        self.assertNotIn("Fictional behaviour", payload)

    def test_legacy_record_currently_counts_as_open_coverage(self):
        path = self.root / "improvements" / "02-second.md"
        path.write_text(check.read(path).replace("status: in-progress", "status: legacy")
                        .replace("horizon: next", "horizon: legacy"), encoding="utf-8")
        data = people_report.build()
        self.assertEqual(data["coverage"]["pillars"][0]["open"], 2)

    def test_full_report_and_health_commands_stay_in_fixture_root(self):
        result, output = self.capture(check.main, ["check.py", "all"])
        self.assertEqual(result, 0)
        self.assertIn("validate: 0 error(s), 0 warning(s)", output)
        self.assertIn("## Evidence by pillar", output)
        self.assertIn("## Team profiles not reviewed", output)
        result, output = self.capture(report.main, ["report.py"])
        self.assertEqual(result, 0)
        self.assertEqual(output, "report: reports/dashboard.html (2 records)\n")
        result, output = self.capture(people_report.main, ["people_report.py"])
        self.assertEqual(result, 0)
        self.assertEqual(output, "people report: reports/people.html (1 team, 1 achievements)\n")
        for name in ("dashboard.html", "artifact.html", "data.json", "people.html", "people-data.json"):
            self.assertTrue((self.root / "reports" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
