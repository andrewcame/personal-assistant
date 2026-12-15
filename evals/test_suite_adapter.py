"""Offline suite adapter tests using only synthetic temporary records."""
import json
import hashlib
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path


ADAPTER = Path(__file__).resolve().parents[1] / "scripts" / "suite_adapter.py"


class PersonalAdapterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "source"
        (self.source / "challenges").mkdir(parents=True)
        (self.source / "improvements").mkdir()
        self.ready = self.root / "ready"
        self.output = self.root / "result.json"
        self.env = os.environ.copy()
        self.env.pop("AC_HARNESS_PRESENTATION_PATH", None)
        self.env.update(AC_HARNESS_AI="disabled", AC_HARNESS_NONINTERACTIVE="1",
                        AC_HARNESS_ATTEMPT_ID="fictional-attempt",
                        AC_HARNESS_READY_PATH=str(self.ready),
                        AC_HARNESS_RESULT_PATH=str(self.output))

    def put_record(self, folder, name, text):
        (self.source / folder / name).write_text(text, encoding="utf-8")

    def command(self):
        return [sys.executable, str(ADAPTER), "--no-ai", "--root", str(self.source)]

    def run_adapter(self):
        self.ready.touch()
        result = subprocess.run(self.command(), env=self.env, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return json.loads(self.output.read_text(encoding="utf-8"))

    def test_counts_only_metadata_and_reports_notion_unavailable(self):
        self.put_record("challenges", "01-fiction.md", """---
id: CH-01
status: open
horizon: now
people: [SECRETTEAMALIAS]
---
# SECRET RECORD TITLE
SECRET TEAM EVIDENCE AND OBJECTIVE
""")
        self.put_record("improvements", "02-fiction.md", """---
id: IMP-02
status: in-progress
horizon: next
---
# OTHER SECRET TITLE
""")
        (self.source / "team").mkdir()
        (self.source / "team" / "fake.md").write_text("SECRET TEAM PROFILE", encoding="utf-8")
        payload = self.run_adapter()
        result = payload["result"]
        self.assertEqual((payload["attempt_id"], payload["ai_invocations"], payload["brief"]),
                         ("fictional-attempt", 0, []))
        self.assertEqual(payload["reason"], "source_unavailable")
        self.assertEqual((result["source"], result["outcome"], result["status"]),
                         ("personal", "partial", "unknown"))
        self.assertEqual(result["coverage"], {"configured": 2, "observed": 1, "complete": False})
        self.assertEqual(result["checks"]["records"]["data"],
                         {"total": 2, "by_kind": {"challenge": 1, "improvement": 1},
                          "by_status": {"open": 1, "in-progress": 1},
                          "by_horizon": {"now": 1, "next": 1}})
        self.assertEqual(result["checks"]["notion"]["collection"], "failed")
        self.assertEqual(result["checks"]["notion"]["status"], "unknown")
        for private in ("SECRET", "CH-01", "IMP-02"):
            self.assertNotIn(private, json.dumps(payload))

    def test_invalid_or_missing_source_does_not_claim_empty_success(self):
        self.put_record("challenges", "01-fiction.md", "---\nid: CH-01\n---\n")
        payload = self.run_adapter()
        result = payload["result"]
        self.assertEqual(result["outcome"], "failed")
        self.assertEqual(result["coverage"]["observed"], 0)
        self.assertEqual(result["checks"]["records"]["data"], {})
        self.assertEqual(result["checks"]["records"]["collection"], "failed")
        (self.source / "challenges" / "01-fiction.md").unlink()
        (self.source / "challenges").rmdir()
        self.assertEqual(self.run_adapter()["result"]["checks"]["records"]["collection"], "failed")

    def test_protocol_requires_no_ai_and_noninteractive_environment(self):
        self.ready.touch()
        for command, env in (
            ([sys.executable, str(ADAPTER), "--root", str(self.source)], self.env),
            (self.command(), {**self.env, "AC_HARNESS_AI": "enabled"}),
            (self.command(), {**self.env, "AC_HARNESS_NONINTERACTIVE": "0"}),
            (self.command(), {**self.env, "AC_HARNESS_ATTEMPT_ID": ""}),
        ):
            result = subprocess.run(command, env=env, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.output.exists())

    def test_waits_for_ready_marker_before_reading_sources_or_writing(self):
        process = subprocess.Popen(self.command(), env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            time.sleep(0.3)
            self.assertIsNone(process.poll())
            self.assertFalse(self.output.exists())
            self.put_record("challenges", "01-fiction.md",
                            "---\nid: CH-01\nstatus: open\nhorizon: now\n---\n")
            self.ready.touch()
            _, stderr = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 0, stderr.decode())
            self.assertEqual(json.loads(self.output.read_text(encoding="utf-8"))
                             ["result"]["checks"]["records"]["data"]["total"], 1)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()

    def presentation_fixture(self):
        self.put_record("challenges", "01-fiction.md", """---
id: CH-01
status: open
horizon: now
---
# Challenge 01 — Fictional private title
""")
        for folder in ("state", "context/discovery-calls"):
            (self.source / folder).mkdir(parents=True, exist_ok=True)
        (self.source / "state/now.md").write_text("## Upcoming\n", encoding="utf-8")
        for path in ("context/leadership-direction.md", "context/industry-signals.md"):
            (self.source / path).write_text("# Fictional\n", encoding="utf-8")

    def test_explicit_v1_and_v2_presentation_is_private_and_bound_to_run(self):
        self.presentation_fixture()
        approvals = self.root / "approvals.json"
        approvals.write_text(json.dumps({"schema_version": 1, "fields": {
            "CH-01:title": hashlib.sha256(b"Fictional private title").hexdigest()
        }}), encoding="utf-8")
        self.ready.touch()
        for version in (1, 2):
            with self.subTest(version=version):
                cfg = {"schema_version": 1, "view_model_version": version}
                if version == 2:
                    cfg["approvals_path"] = str(approvals)
                config = self.root / f"config{version}.json"
                config.write_text(json.dumps(cfg), encoding="utf-8")
                sidecar = self.root / f"sidecar{version}.json"
                env = {**self.env, "AC_HARNESS_PRESENTATION_PATH": str(sidecar)}
                run = subprocess.run(self.command() + ["--presentation-config", str(config)],
                                     env=env, capture_output=True, timeout=10)
                self.assertEqual(run.returncode, 0, run.stderr.decode())
                payload = json.loads(self.output.read_text(encoding="utf-8"))
                private = json.loads(sidecar.read_text(encoding="utf-8"))
                self.assertEqual(set(private), {"schema_version", "source", "suite_run_id", "payload"})
                self.assertEqual(private["suite_run_id"], payload["result"]["run_id"])
                self.assertEqual((private["schema_version"], private["source"], private["payload"]["schema_version"]),
                                 (1, "personal", version))
                self.assertEqual(payload["result"]["coverage"], {"configured": 2, "observed": 1, "complete": False})
                self.assertEqual(payload["result"]["status"], "unknown")
                self.assertNotIn("Fictional private title", json.dumps(payload))
                if version == 2:
                    self.assertEqual(private["payload"]["plan"]["items"][0]["title"]["text"],
                                     "Fictional private title")
                    self.assertNotIn("approvals_path", json.dumps(private))
                else:
                    self.assertEqual(private["payload"]["sections"]["focus"]["status"], "unavailable")

    def test_presentation_requires_both_configuration_and_destination(self):
        self.ready.touch()
        config = self.root / "config.json"
        config.write_text('{"schema_version":1,"view_model_version":1}', encoding="utf-8")
        for args, env in ((["--presentation-config", str(config)], self.env),
                          ([], {**self.env, "AC_HARNESS_PRESENTATION_PATH": str(self.root / "sidecar")})):
            result = subprocess.run(self.command() + args, env=env, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(self.output.exists())

    def test_private_destination_and_configuration_fail_closed(self):
        self.presentation_fixture()
        self.ready.touch()
        config = self.root / "config.json"
        sidecar = self.root / "sidecar.json"
        cases = [
            ({"schema_version": 1, "view_model_version": 3}, sidecar),
            ({"schema_version": 1, "view_model_version": 2}, sidecar),
            ({"schema_version": 1, "view_model_version": 2, "approvals_path": "relative"}, sidecar),
            ({"schema_version": 1, "view_model_version": 1}, self.output),
            ({"schema_version": 1, "view_model_version": 1}, self.source / "unsafe.json"),
        ]
        for cfg, destination in cases:
            with self.subTest(cfg=cfg, destination=destination):
                config.write_text(json.dumps(cfg), encoding="utf-8")
                env = {**self.env, "AC_HARNESS_PRESENTATION_PATH": str(destination)}
                run = subprocess.run(self.command() + ["--presentation-config", str(config)],
                                     env=env, capture_output=True, timeout=10)
                self.assertNotEqual(run.returncode, 0)
                self.assertFalse(self.output.exists())
                self.assertFalse(sidecar.exists())
        sidecar.write_text("unchanged", encoding="utf-8")
        config.write_text('{"schema_version":1,"view_model_version":1}', encoding="utf-8")
        env = {**self.env, "AC_HARNESS_PRESENTATION_PATH": str(sidecar)}
        run = subprocess.run(self.command() + ["--presentation-config", str(config)],
                             env=env, capture_output=True, timeout=10)
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(sidecar.read_text(encoding="utf-8"), "unchanged")

    def test_presentation_waits_for_ready_and_missing_records_fail_closed(self):
        config = self.root / "config.json"
        config.write_text('{"schema_version":1,"view_model_version":1}', encoding="utf-8")
        sidecar = self.root / "sidecar.json"
        env = {**self.env, "AC_HARNESS_PRESENTATION_PATH": str(sidecar)}
        process = subprocess.Popen(self.command() + ["--presentation-config", str(config)],
                                   env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            time.sleep(0.3)
            self.assertIsNone(process.poll())
            self.assertFalse(sidecar.exists())
            self.put_record("challenges", "01-invalid.md", "---\nid: CH-01\n---\n")
            self.ready.touch()
            process.communicate(timeout=10)
            self.assertNotEqual(process.returncode, 0)
            self.assertFalse(sidecar.exists())
            self.assertFalse(self.output.exists())
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


if __name__ == "__main__":
    unittest.main()
