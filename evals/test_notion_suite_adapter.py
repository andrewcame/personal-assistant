"""Fictional operational-handshake tests against the selected harness contract."""
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SELECTED = os.environ.get("AC_HARNESS_TEST_SRC")
if SELECTED:
    sys.path.insert(0, SELECTED)
sys.path.insert(0, str(ROOT / "scripts"))
import notion_suite_adapter


@unittest.skipUnless(SELECTED, "Set AC_HARNESS_TEST_SRC to the selected harness source")
class OperationalAdapterTests(unittest.TestCase):
    def setUp(self):
        import ac_harness
        from ac_harness.contracts import validate

        self.assertTrue(Path(ac_harness.__file__).resolve().is_relative_to(Path(SELECTED).resolve()))
        self.validate = validate
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.ready = self.root / "ready"
        self.result = self.root / "result.json"
        self.env = {
            "AC_HARNESS_AI": "disabled", "AC_HARNESS_NONINTERACTIVE": "1",
            "AC_HARNESS_ATTEMPT_ID": "fictional-attempt",
            "AC_HARNESS_READY_PATH": str(self.ready),
            "AC_HARNESS_RESULT_PATH": str(self.result),
        }

    def run_ready(self, producer):
        self.ready.touch()
        before = dt.datetime.now(dt.timezone.utc)
        code = notion_suite_adapter.run_adapter(["--no-ai"], env=self.env, producer=producer)
        after = dt.datetime.now(dt.timezone.utc)
        self.assertEqual(code, 0)
        self.assertLessEqual(self.result.stat().st_size, notion_suite_adapter.MAX_RESULT_BYTES)
        output = json.loads(self.result.read_text(encoding="utf-8"))
        self.validate(output["result"])
        self.assertEqual(set(output), {"adapter_schema_version", "attempt_id", "ai_invocations",
                                       "result", "reason", "brief"})
        self.assertEqual((output["adapter_schema_version"], output["attempt_id"],
                          output["ai_invocations"], output["brief"]),
                         (1, "fictional-attempt", 0, []))
        start = dt.datetime.fromisoformat(output["result"]["started_at"])
        end = dt.datetime.fromisoformat(output["result"]["completed_at"])
        self.assertLessEqual(before, start)
        self.assertLessEqual(start, end)
        self.assertLessEqual(end, after)
        self.assertNotIn("fictional private source text", json.dumps(output))
        return output

    def test_success_and_skipped_ideas_have_accurate_coverage(self):
        output = self.run_ready(lambda _path: "refreshed")
        result = output["result"]
        self.assertIsNone(output["reason"])
        self.assertEqual(result["coverage"], {"configured": 2, "observed": 1, "complete": False})
        self.assertEqual((result["outcome"], result["status"]), ("success", "unknown"))
        self.assertEqual(result["checks"]["notion_todo"]["collection"], "observed")
        self.assertEqual(result["checks"]["ideas"]["collection"], "missing")
        self.assertIsNone(result["checks"]["ideas"]["observed_at"])
        self.assertEqual(result["checks"]["ideas"]["freshness"], "missing")
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["changes"], [])

    def test_existing_producer_is_invoked_with_refresh_without_exposing_its_output(self):
        import notion_snapshot_export

        with patch.dict(os.environ, {"NOTION_TOKEN": "fictional-token",
                                     "LOCALAPPDATA": str(self.root)}), \
                patch.object(notion_snapshot_export, "_export",
                             return_value=("private-folder", 1, 0, "deferred", "refreshed")) as export:
            output = self.run_ready(notion_suite_adapter._produce)
        self.assertEqual(export.call_count, 1)
        self.assertEqual(export.call_args.kwargs["refresh_token"], "fictional-token")
        self.assertIsNone(output["reason"])
        self.assertNotIn("fictional-token", json.dumps(output))
        self.assertNotIn("private-folder", json.dumps(output))

    def test_fictional_source_runs_through_real_refresh_and_review_gate(self):
        import notion_alias_map as aliases
        import notion_content_import as content
        import notion_local_review as review
        import notion_private_bundle as bundles
        import notion_snapshot_export as export
        import overview_private
        from test_notion_content_import import CARD_A, MAP, Opener, card

        source = content.card_data(card(CARD_A, ["BLOCKED"]))
        record = content.record_for("todo_card", CARD_A, source, content.transform(source, MAP), MAP)
        store = {"schema_version": 1, "approvals": [{**record, "attestation": review.ATTESTATION}]}
        inventory = {"schema_version": 1, "status": "complete", "to_do_scope": "open",
                     "cards": [], "ideas": [], "ideas_status": "not_read_deferred"}
        v2 = json.loads((ROOT / "evals" / "fixtures" / "overview-private-v2.json").read_text())
        for row in v2["plan"]["items"]:
            row["title"] = {"status": "pending", "text": None}
            for step in row["steps"] or []:
                step["description"] = {"status": "pending", "text": None}
        for row in v2["upcoming"]["items"]:
            row["text"] = {"status": "pending", "text": None}
        for row in v2["signals"]["items"]:
            row["title"] = {"status": "pending", "text": None}
        private_root = self.root / export.PRIVATE_NAME
        private_root.mkdir()
        opener = Opener()
        with patch.dict(os.environ, {"NOTION_TOKEN": "fictional-token", "LOCALAPPDATA": str(self.root)}), \
                patch("urllib.request.build_opener", return_value=opener), \
                patch.object(export, "_verify_private_root"), \
                patch.object(export, "_read_inventory", return_value=inventory), \
                patch.object(aliases, "load_map", return_value=MAP), \
                patch.object(review, "allowed_aliases", return_value={"ZZ"}), \
                patch.object(review, "load_approval_store", return_value=store), \
                patch.object(overview_private, "build", return_value=v2), \
                patch.object(bundles, "_new_dir", side_effect=lambda path, **kwargs: path.mkdir()), \
                patch.object(bundles, "_write_new", side_effect=lambda path, data: path.write_bytes(data)):
            output = self.run_ready(notion_suite_adapter._produce)
        self.assertIsNone(output["reason"])
        self.assertEqual(len(opener.requests), 3)
        folder = next(private_root.iterdir())
        saved = json.loads((folder / "saved-inventory.json").read_text())
        self.assertEqual([row["review_status"] for row in saved["cards"]], ["approved", "pending"])
        self.assertIsNone(saved["cards"][1]["content"])
        self.assertNotIn("Fictional Person", json.dumps(output))
        self.assertNotIn("ZZ task", json.dumps(output))

    def test_auth_and_transport_failures_are_not_observations(self):
        for reason in ("auth_required", "auth_expired", "source_unavailable", "invalid_source"):
            with self.subTest(reason=reason):
                output = self.run_ready(lambda _path: reason)
                self.assertEqual(output["reason"],
                                 "configuration_error" if reason == "invalid_source" else reason)
                todo = output["result"]["checks"]["notion_todo"]
                self.assertEqual((todo["outcome"], todo["collection"], todo["status"],
                                  todo["observed_at"], todo["freshness"]),
                                 ("failed", "failed", "unknown", None, "missing"))
                self.assertEqual(output["result"]["outcome"], "failed")

    def test_ready_timeout_precedes_producer_and_state_creation(self):
        calls = []
        with patch.object(notion_suite_adapter.tempfile, "TemporaryDirectory") as temporary, \
                patch.object(subprocess, "Popen") as child:
            code = notion_suite_adapter.run_adapter(
                ["--no-ai"], env=self.env, producer=lambda _: calls.append(1), timeout=0)
        temporary.assert_not_called()
        child.assert_not_called()
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])
        self.assertFalse(self.result.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_unexpected_error_does_not_leak_exception_type_or_text(self):
        private_error = type("fictional_private_source_text", (Exception,), {})

        def fail(_path):
            raise private_error("fictional private source text")

        output = self.run_ready(fail)
        self.assertEqual(output["reason"], "configuration_error")
        self.assertEqual(output["result"]["checks"]["notion_todo"]["diagnostics"],
                         ["Notion refresh failed"])
        self.assertNotIn("fictional_private_source_text", json.dumps(output))

    def test_no_ai_and_noninteractive_are_required(self):
        self.ready.touch()
        for changed in (
            {"AC_HARNESS_AI": "enabled"}, {"AC_HARNESS_NONINTERACTIVE": "0"},
            {"AC_HARNESS_ATTEMPT_ID": ""},
        ):
            with self.subTest(changed=changed):
                calls = []
                code = notion_suite_adapter.run_adapter(
                    ["--no-ai"], env={**self.env, **changed}, producer=lambda _: calls.append(1))
                self.assertEqual(code, 2)
                self.assertFalse(calls)
                self.assertFalse(self.result.exists())

    def test_optional_presentation_target_is_never_written(self):
        self.ready.touch()
        presentation = self.root / "private.json"
        self.env["AC_HARNESS_PRESENTATION_PATH"] = str(presentation)
        code = notion_suite_adapter.run_adapter(["--no-ai"], env=self.env, producer=lambda _: "refreshed")
        self.assertEqual(code, 0)
        self.assertFalse(presentation.exists())
        presentation.write_text("unchanged", encoding="utf-8")
        code = notion_suite_adapter.run_adapter(["--no-ai"], env=self.env, producer=lambda _: "refreshed")
        self.assertEqual(code, 0)
        self.assertEqual(presentation.read_text(encoding="utf-8"), "unchanged")
        self.env["AC_HARNESS_PRESENTATION_PATH"] = str(self.result)
        before = self.result.read_bytes()
        code = notion_suite_adapter.run_adapter(["--no-ai"], env=self.env, producer=lambda _: "refreshed")
        self.assertEqual(code, 2)
        self.assertEqual(self.result.read_bytes(), before)

    def test_result_cannot_replace_the_ready_marker_through_a_hardlink(self):
        self.ready.write_text("unchanged", encoding="utf-8")
        os.link(self.ready, self.result)
        calls = []
        code = notion_suite_adapter.run_adapter(
            ["--no-ai"], env=self.env, producer=lambda _: calls.append(1))
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])
        self.assertEqual(self.ready.read_text(encoding="utf-8"), "unchanged")

    def test_actual_process_missing_auth_uses_no_private_producer_or_stdout(self):
        self.ready.touch()
        env = os.environ.copy()
        env.pop("NOTION_TOKEN", None)
        env.pop("AC_HARNESS_PRESENTATION_PATH", None)
        env.update(self.env)
        env["PYTHONPATH"] = SELECTED
        run = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "notion_suite_adapter.py"), "--no-ai"],
            env=env, input=b"", stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, b"", b""))
        output = json.loads(self.result.read_text(encoding="utf-8"))
        self.validate(output["result"])
        self.assertEqual(output["reason"], "auth_required")
        self.assertEqual(output["attempt_id"], "fictional-attempt")


if __name__ == "__main__":
    unittest.main()
