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

    def run_ready(self, producer, *, presentation=False, inventory=True):
        self.ready.touch()
        args = ["--no-ai"]
        if inventory:
            inventory_path = self.root / "saved-inventory.json"
            inventory_path.touch()
            args += ["--inventory", str(inventory_path)]
        if presentation:
            config = self.root / "producer.json"
            config.write_text('{"schema_version":1,"view_model_version":4}', encoding="utf-8")
            args += ["--presentation-config", str(config)]
            self.env["AC_HARNESS_PRESENTATION_PATH"] = str(self.root / "presentation.json")
        before = dt.datetime.now(dt.timezone.utc)
        code = notion_suite_adapter.run_adapter(args, env=self.env, producer=producer)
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
        output = self.run_ready(lambda _path, _presentation: (
            "refreshed", None, dt.datetime.now(dt.timezone.utc).isoformat()))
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
                             return_value=("snapshot-mvp-" + "a" * 32, 1, 0, "deferred", "refreshed")) as export, \
                patch("notion_alias_map.open_private", side_effect=lambda *a, **k: os.open(
                    self.root / "refresh-status.json", os.O_RDONLY)):
            (self.root / "refresh-status.json").write_text(json.dumps({
                "status": "refreshed", "observed_at": dt.datetime.now(dt.timezone.utc).isoformat()}))
            # The source observation must be made inside the harness attempt.
            def export_now(*args, **kwargs):
                (self.root / "refresh-status.json").write_text(json.dumps({
                    "status": "refreshed", "observed_at": dt.datetime.now(dt.timezone.utc).isoformat()}))
                return ("snapshot-mvp-" + "a" * 32, 1, 0, "deferred", "refreshed")
            export.side_effect = export_now
            output = self.run_ready(None)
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
        idea_id = "11111111-1111-1111-1111-111111111111"
        idea = {"text": "Fictional saved idea", "children": []}
        idea_record = {"kind": "idea_group", "item_id": idea_id, "original_hash": "c" * 64,
                       "sanitized_hash": review.digest(content.encoded(idea)),
                       "mapping_revision": review.mapping_revision(MAP),
                       "attestation": review.BULK_ATTESTATION}
        store = {"schema_version": 1, "approvals": [
            {**record, "attestation": review.ATTESTATION}, idea_record]}
        inventory = {"schema_version": 1, "status": "complete", "to_do_scope": "open",
                     "cards": [], "ideas": [{"id": idea_id, "review_status": "approved",
                                              "content": idea}], "ideas_status": "read"}
        v2 = json.loads((ROOT / "evals" / "fixtures" / "overview-private-v2.json").read_text())
        for row in v2["plan"]["items"]:
            row["title"] = {"status": "pending", "text": None}
            for step in row["steps"] or []:
                step["description"] = {"status": "pending", "text": None}
        for row in v2["upcoming"]["items"]:
            row["text"] = {"status": "pending", "text": None}
        for row in v2["signals"]["items"]:
            row["title"] = {"status": "pending", "text": None}
        def build_v2(_root, _approvals, generated):
            return {**v2, "generated_at": generated,
                    **{name: {**v2[name], "observed_at": generated}
                       for name in ("plan", "upcoming", "signals")}}
        private_root = self.root / export.PRIVATE_NAME
        private_root.mkdir()
        class CheckedOpener(Opener):
            def open(inner, request, timeout):
                self.assertNotIn("NOTION_TOKEN", os.environ)
                self.assertEqual(request.get_header("Authorization"), "Bearer fictional-token")
                return super().open(request, timeout)

        opener = CheckedOpener()
        with patch.dict(os.environ, {"NOTION_TOKEN": "fictional-token", "LOCALAPPDATA": str(self.root)}), \
                patch("urllib.request.build_opener", return_value=opener), \
                patch.object(export, "_verify_private_root"), \
                patch.object(export, "_read_private_inventory", return_value=inventory), \
                patch.object(aliases, "load_map", return_value=MAP), \
                patch.object(aliases, "open_private", side_effect=lambda path, **kwargs: os.open(path, os.O_RDONLY)), \
                patch.object(review, "allowed_aliases", return_value={"ZZ"}), \
                patch.object(review, "load_approval_store", return_value=store), \
                patch.object(overview_private, "build", side_effect=build_v2), \
                patch.object(bundles, "_new_dir", side_effect=lambda path, **kwargs: path.mkdir()), \
                patch.object(bundles, "_write_new", side_effect=lambda path, data: path.write_bytes(data)):
            output = self.run_ready(None, presentation=True)
        self.assertIsNone(output["reason"])
        self.assertEqual(len(opener.requests), 3)
        folder = next(private_root.iterdir())
        saved = json.loads((folder / "saved-inventory.json").read_text())
        self.assertEqual([row["review_status"] for row in saved["cards"]], ["approved", "pending"])
        self.assertIsNone(saved["cards"][1]["content"])
        self.assertNotIn("Fictional Person", json.dumps(output))
        self.assertNotIn("ZZ task", json.dumps(output))
        wrapper = json.loads((self.root / "presentation.json").read_text())
        self.assertEqual(set(wrapper), {"schema_version", "source", "suite_run_id", "payload"})
        self.assertEqual((wrapper["schema_version"], wrapper["source"], wrapper["suite_run_id"]),
                         (1, "personal", output["result"]["run_id"]))
        payload = wrapper["payload"]
        self.assertEqual(payload["schema_version"], 4)
        self.assertEqual(payload["notion"]["todo"]["freshness"], "unknown")
        self.assertIsNone(payload["notion"]["todo"]["observed_at"])
        self.assertEqual(payload["notion"]["ideas"]["status"], "partial")
        self.assertEqual(payload["notion"]["ideas"]["freshness"], "unknown")
        self.assertIsNone(payload["notion"]["ideas"]["observed_at"])
        self.assertEqual(payload["notion"]["ideas"]["items"][0]["title"]["text"], "Fictional saved idea")
        self.assertEqual(output["result"]["checks"]["notion_todo"]["observed_at"],
                         json.loads((folder / "refresh-status.json").read_text())["observed_at"])
        from ac_harness import dashboard
        policy = json.loads((folder / "display-policy.json").read_text())
        dashboard._domain("personal", payload, [], dt.datetime.now(dt.timezone.utc), 86400,
                          policy, snapshot_only=True)
        policy["text_sha256"] = {}
        with self.assertRaises(ValueError):
            dashboard._domain("personal", payload, [], dt.datetime.now(dt.timezone.utc), 86400,
                              policy, snapshot_only=True)

    def test_auth_and_transport_failures_are_not_observations(self):
        for reason in ("auth_required", "auth_expired", "source_unavailable", "invalid_source"):
            with self.subTest(reason=reason):
                output = self.run_ready(lambda _path, _presentation: (reason, None, None))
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
                ["--no-ai"], env=self.env, producer=lambda *_: calls.append(1), timeout=0)
        temporary.assert_not_called()
        child.assert_not_called()
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])
        self.assertFalse(self.result.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_unexpected_error_does_not_leak_exception_type_or_text(self):
        private_error = type("fictional_private_source_text", (Exception,), {})

        def fail(_path, _presentation):
            raise private_error("fictional private source text")

        output = self.run_ready(fail)
        self.assertEqual(output["reason"], "configuration_error")

    def test_nonexistent_inventory_reports_configuration_error_before_auth(self):
        with patch.dict(os.environ, {"NOTION_TOKEN": ""}):
            output = self.run_ready(lambda _path, presentation: notion_suite_adapter._produce(
                self.root / "missing-inventory.json", presentation, ""))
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
                    ["--no-ai"], env={**self.env, **changed}, producer=lambda *_: calls.append(1))
                self.assertEqual(code, 2)
                self.assertFalse(calls)
                self.assertFalse(self.result.exists())

    def test_presentation_requires_exact_policy_and_safe_unoccupied_destination(self):
        self.ready.touch()
        presentation = self.root / "private.json"
        self.env["AC_HARNESS_PRESENTATION_PATH"] = str(presentation)
        calls = []
        producer = lambda *_: calls.append(1)
        config = self.root / "policy.json"
        config.write_text('{"schema_version":1,"view_model_version":4}', encoding="utf-8")
        args = ["--no-ai", "--presentation-config", str(config)]
        self.assertEqual(notion_suite_adapter.run_adapter(["--no-ai"], env=self.env, producer=producer), 2)
        self.assertEqual(notion_suite_adapter.run_adapter(args, env={**self.env, "AC_HARNESS_PRESENTATION_PATH": ""},
                                                          producer=producer), 2)
        for invalid in ('{"schema_version":1,"view_model_version":3}',
                        '{"schema_version":true,"view_model_version":4}',
                        '{"schema_version":1,"view_model_version":4,"approval":"new"}',
                        '{"schema_version":1,"schema_version":1,"view_model_version":4}'):
            config.write_text(invalid, encoding="utf-8")
            self.assertEqual(notion_suite_adapter.run_adapter(args, env=self.env, producer=producer), 2)
        config.write_text('{"schema_version":1,"view_model_version":4}', encoding="utf-8")
        presentation.write_text("unchanged", encoding="utf-8")
        self.assertEqual(notion_suite_adapter.run_adapter(args, env=self.env, producer=producer), 2)
        self.assertEqual(presentation.read_text(encoding="utf-8"), "unchanged")
        self.env["AC_HARNESS_PRESENTATION_PATH"] = str(self.result)
        self.assertEqual(notion_suite_adapter.run_adapter(args, env=self.env, producer=producer), 2)
        self.assertEqual(calls, [])

    def test_failed_refresh_never_publishes_presentation(self):
        output = self.run_ready(lambda *_: ("auth_expired", None, None), presentation=True)
        self.assertEqual(output["reason"], "auth_expired")
        self.assertFalse((self.root / "presentation.json").exists())

    def test_missing_inventory_reports_configuration_error_without_export(self):
        with patch.dict(os.environ, {"NOTION_TOKEN": "fictional-token", "LOCALAPPDATA": str(self.root)}):
            output = self.run_ready(None, inventory=False)
        self.assertEqual(output["reason"], "configuration_error")

    def test_inherited_token_is_absent_from_child_environment_and_passed_to_fetch(self):
        import notion_snapshot_export

        def fake_export(*_args, **kwargs):
            self.assertEqual(kwargs["refresh_token"], "fictional-token")
            self.assertNotIn("NOTION_TOKEN", os.environ)
            child = subprocess.run(
                [sys.executable, "-c", "import os; print('NOTION_TOKEN' in os.environ)"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=20)
            self.assertEqual((child.stdout.strip(), child.stderr), (b"False", b""))
            return ("snapshot-mvp-" + "a" * 32, 0, 0, "deferred", "auth_expired")

        with patch.dict(os.environ, {"NOTION_TOKEN": "fictional-token",
                                     "LOCALAPPDATA": str(self.root)}), \
                patch.object(notion_snapshot_export, "_export", side_effect=fake_export):
            output = self.run_ready(None)
        self.assertEqual(output["reason"], "auth_expired")
        self.assertNotIn("fictional-token", json.dumps(output))

    def test_blank_token_does_not_use_other_credentials_or_fetch(self):
        import notion_snapshot_export

        with patch.dict(os.environ, {"NOTION_TOKEN": " ", "KAFKA_TOKEN": "fictional-other",
                                     "AZURE_TOKEN": "fictional-other"}), \
                patch.object(notion_snapshot_export, "_export") as export:
            output = self.run_ready(None, presentation=True)
        export.assert_not_called()
        self.assertEqual(output["reason"], "auth_required")
        self.assertFalse((self.root / "presentation.json").exists())

    def test_result_cannot_replace_the_ready_marker_through_a_hardlink(self):
        self.ready.write_text("unchanged", encoding="utf-8")
        os.link(self.ready, self.result)
        calls = []
        code = notion_suite_adapter.run_adapter(
            ["--no-ai"], env=self.env, producer=lambda *_: calls.append(1))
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
        (self.root / "saved-inventory.json").touch()
        run = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "notion_suite_adapter.py"), "--no-ai",
             "--inventory", str(self.root / "saved-inventory.json")],
            env=env, input=b"", stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        self.assertEqual((run.returncode, run.stdout, run.stderr), (0, b"", b""))
        output = json.loads(self.result.read_text(encoding="utf-8"))
        self.validate(output["result"])
        self.assertEqual(output["reason"], "auth_required")
        self.assertEqual(output["attempt_id"], "fictional-attempt")


if __name__ == "__main__":
    unittest.main()
