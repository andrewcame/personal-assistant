"""Synthetic end-to-end handoff tests; no real Notion or private data."""
import copy
import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
import contextlib
import io as text_io
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notion_alias_map as aliases
import notion_local_review as review
import notion_overview_handoff as handoff
import notion_private_bundle as bundles
from test_notion_content_import import MAP, Opener, PRIVATE, ROOT_A, CHILD, Response, block, listing

NOW = dt.datetime(2040, 1, 1, 12, tzinfo=dt.timezone.utc)


@unittest.skipUnless(os.name == "nt", "Windows protected ACLs")
class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.private = base / "private"
        bundles._new_dir(self.private)
        self.map_path, self.approval_path = self.private / "map", self.private / "approvals"
        self.map_path.touch()
        self.approval_path.touch()
        project = base / "fictional-project"
        for folder in ("challenges", "improvements", "state", "context", "context\\discovery-calls"):
            (project / folder).mkdir(parents=True, exist_ok=True)
        (project / "state" / "now.md").write_text("## Upcoming\n- Fictional item\n", encoding="utf-8")
        (project / "context" / "leadership-direction.md").write_text("# Fictional\n", encoding="utf-8")
        (project / "context" / "industry-signals.md").write_text("# Fictional\n", encoding="utf-8")
        self.store = {"schema_version": 1, "approvals": []}
        self.mapping = MAP
        for item in (
            patch.object(handoff, "ROOT", project),
            patch.object(aliases, "load_map", side_effect=lambda *a: self.mapping),
            patch.object(review, "load_approval_store", side_effect=lambda *a: review.validate_store(self.store)),
        ):
            item.start()
            self.addCleanup(item.stop)

    def run_handoff(self, store, *, opener=None, console=None, include_ideas=True, now=NOW, on_stage=None):
        return handoff.run(store, "fictional-secret-token", opener or Opener(),
                           self.map_path, self.approval_path, {"ZZ"},
                           console=console, review_cards=False, include_ideas=include_ideas,
                           now=lambda: now, synthetic=True, on_stage=on_stage)

    def test_complete_run_and_unchanged_timed_approval_reuse(self):
        console = (io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO())
        opener = Opener()
        with bundles.BundleStore(self.private) as store:
            success, count, ideas_count, todo_status, ideas_status = self.run_handoff(
                store, console=console, opener=opener)
            state, pair = store.resolve()
            payload, receiver = map(json.loads, pair)
            self.assertEqual((count, ideas_count), (2, 2))
            self.assertEqual((todo_status, ideas_status), ("partial", "available"))
            self.assertEqual(state["last_success"], success)
            self.assertEqual(state["latest_attempt"]["status"], "success")
            self.assertEqual(payload["schema_version"], 3)
            self.assertEqual(payload["notion"]["todo"]["status"], "partial")
            self.assertTrue(all(x["selection"] == "open" for x in payload["notion"]["todo"]["items"]))
            self.assertEqual(payload["notion"]["ideas"]["status"], "available")
            self.assertEqual(set(success["evidence"]), {"grant", "confirmation", "observation"})
            self.assertEqual(set(receiver), {"allowed_hosts", "max_age_seconds", "display_policy"})
            self.assertEqual(receiver["allowed_hosts"], [])
            self.assertEqual(receiver["display_policy"]["ideas_bulk_approval"]["approved_at"], NOW.isoformat())
            manifest_path = self.private / success["consumer_manifest_path"]
            manifest = json.loads(bundles._read(manifest_path, bundles.LIMIT))
            self.assertTrue(manifest["synthetic"])
            self.assertEqual(manifest["domains"]["personal"]["display_policy"], receiver["display_policy"])
            self.assertEqual(manifest["domains"]["personal"]["payload_path"],
                             str(self.private / success["payload_path"]))
            self.assertEqual(manifest["domains"]["personal"]["health"]["status"], "unknown")
            for name in ("team", "sre", "tests"):
                self.assertEqual(manifest["domains"][name]["health"]["execution"], "pending")
                self.assertIsNone(manifest["domains"][name]["payload_path"])
            self.assertNotIn(PRIVATE, json.dumps(payload))
            self.assertNotIn("fictional-secret-token", json.dumps([payload, receiver]))
            self.assertNotIn(PRIVATE, console[1].getvalue())
            for request in opener.requests:
                method = request.get_method()
                path = urlsplit(request.full_url).path
                self.assertTrue(method == "GET" or
                                (method == "POST" and path.endswith(handoff.dry.TODO_PATH)))
            evidence = store.last_evidence()
            self.assertNotIn(PRIVATE.encode(), b"".join(evidence.values()))
            observation = json.loads(evidence["observation"])
            self.assertEqual(observation["run_id"], success["run_id"])
            self.assertEqual(observation["todo"]["observed_at"],
                             payload["notion"]["todo"]["observed_at"])
            self.assertEqual(observation["ideas"]["attempted_at"],
                             payload["notion"]["ideas"]["attempted_at"])

            # The exact prior bulk review and valid 90-day grant require no new prompt.
            second = (io.StringIO(""), io.StringIO())
            self.run_handoff(store, console=second)
            self.assertEqual(second[1].getvalue(), "")
            new_state, new_pair = store.resolve()
            self.assertEqual(new_state["latest_attempt"]["status"], "success")
            self.assertEqual(json.loads(new_pair[0])["notion"]["ideas"]["items"],
                             payload["notion"]["ideas"]["items"])

            # An Ideas-free run retains approval evidence without claiming Ideas were read.
            self.run_handoff(store, console=None, include_ideas=False)
            _, third = store.resolve()
            self.assertEqual(json.loads(third[0])["notion"]["ideas"]["status"], "deferred")
            self.assertIsNone(json.loads(third[1])["display_policy"]["ideas_bulk_approval"])
            self.assertEqual(set(store.last_evidence()), {"grant", "confirmation", "observation"})

    def test_expired_grant_requires_new_local_consent(self):
        with bundles.BundleStore(self.private) as store:
            self.run_handoff(store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()))
            prior, old_pair = store.resolve()
            future = NOW + dt.timedelta(days=91)
            with self.assertRaises(review.ReviewError):
                self.run_handoff(store, console=(io.StringIO("no\n"), io.StringIO()), now=future)
            failed, pair = store.resolve()
            self.assertEqual(failed["latest_attempt"]["status"], "failed")
            self.assertEqual(failed["last_success"], prior["last_success"])
            self.assertEqual(pair, old_pair)
            self.run_handoff(store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()),
                             now=future)
            _, new_pair = store.resolve()
            grant = json.loads(new_pair[1])["display_policy"]["ideas_bulk_approval"]
            self.assertEqual(grant["approved_at"], future.isoformat())
            self.assertEqual(dt.datetime.fromisoformat(grant["expires_at"]) - future, dt.timedelta(days=90))

    def test_changed_idea_needs_confirmation_and_failure_keeps_last_pair(self):
        with bundles.BundleStore(self.private) as store:
            self.run_handoff(store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()))
            old_state, old_pair = store.resolve()

            class Changed(Opener):
                def open(self, request, timeout):
                    if ROOT_A in urlsplit(request.full_url).path:
                        return Response(listing([block(CHILD, ROOT_A, "Fictional changed idea", page=False)]))
                    return super().open(request, timeout)

            with self.assertRaises(review.ReviewError):
                self.run_handoff(store, opener=Changed(), console=(io.StringIO("no\n"), io.StringIO()))
            state, pair = store.resolve()
            self.assertEqual(state["latest_attempt"]["status"], "failed")
            self.assertEqual(state["last_success"], old_state["last_success"])
            self.assertEqual(pair, old_pair)

    def test_change_between_local_confirmation_and_second_read_is_rejected(self):
        with bundles.BundleStore(self.private) as store:
            self.run_handoff(store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()))
            old_state, old_pair = store.resolve()

            class ChangedBetweenReads(Opener):
                def __init__(self):
                    super().__init__()
                    self.idea_reads = 0

                def open(self, request, timeout):
                    path = urlsplit(request.full_url).path
                    if path.endswith("/" + handoff.content.PAGES["Ideas"] + "/children") and \
                            "start_cursor=" not in request.full_url:
                        self.idea_reads += 1
                    if ROOT_A in path and self.idea_reads >= 2:
                        return Response(listing([block(CHILD, ROOT_A, "Fictional later change", page=False)]))
                    return super().open(request, timeout)

            with self.assertRaises(review.ReviewError):
                self.run_handoff(store, opener=ChangedBetweenReads(), console=(io.StringIO(""), io.StringIO()))
            state, pair = store.resolve()
            self.assertEqual(state["latest_attempt"]["status"], "failed")
            self.assertEqual(state["last_success"], old_state["last_success"])
            self.assertEqual(pair, old_pair)

    def test_attempt_is_marked_running_before_first_network_request(self):
        with bundles.BundleStore(self.private) as store:
            class Observe(Opener):
                def open(self, request, timeout):
                    state, _ = store.resolve()
                    if state["latest_attempt"]["status"] != "running":
                        raise AssertionError("request preceded durable attempt")
                    return super().open(request, timeout)

            self.run_handoff(store, opener=Observe(), console=(io.StringIO("READ IDEAS\n"
                                                                         "APPROVE CURRENT IDEAS\n"),
                                                             io.StringIO()))

    def test_failure_at_each_handoff_write_preserves_previous_pair(self):
        stages = ("grant:write", "grant:swap", "confirmation:write", "confirmation:swap",
                  "observation:write", "observation:swap",
                  "payload:write", "payload:swap", "policy:write", "policy:swap",
                  "manifest:write", "manifest:swap",
                  "success:write", "success:swap")
        with bundles.BundleStore(self.private) as store:
            self.run_handoff(store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()))
            old_state, old_pair = store.resolve()
        for stage in stages:
            with self.subTest(stage=stage):
                def fail(current):
                    if current == stage:
                        raise bundles.BundleError("injected")

                with bundles.BundleStore(self.private, checkpoint=fail) as store:
                    with self.assertRaises(bundles.BundleError):
                        self.run_handoff(store, console=(io.StringIO(""), io.StringIO()))
                    state, pair = store.resolve()
                    self.assertIn(state["latest_attempt"]["status"], {"failed", "running"})
                    self.assertEqual(state["last_success"], old_state["last_success"])
                    self.assertEqual(pair, old_pair)

    def test_interruption_during_source_read_retains_old_success_and_running_marker(self):
        with bundles.BundleStore(self.private) as store:
            self.run_handoff(store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()))
            old_state, old_pair = store.resolve()

            class Interrupted(Opener):
                def open(self, request, timeout):
                    raise KeyboardInterrupt

            with self.assertRaises(KeyboardInterrupt):
                self.run_handoff(store, opener=Interrupted(), console=(io.StringIO(""), io.StringIO()))
            state, pair = store.resolve()
            self.assertEqual(state["latest_attempt"]["status"], "running")
            self.assertEqual(state["last_success"], old_state["last_success"])
            self.assertEqual(pair, old_pair)

    def test_tampered_manifest_or_attempt_evidence_is_never_resolved(self):
        for item in ("consumer-manifest.json", "observation.json"):
            with self.subTest(item=item):
                root = self.private / ("fixture-" + item)
                bundles._new_dir(root)
                with bundles.BundleStore(root) as store:
                    success, _, _, _, _ = self.run_handoff(
                        store, console=(io.StringIO("READ IDEAS\nAPPROVE CURRENT IDEAS\n"), io.StringIO()))
                    (root / success["run_id"] / item).write_bytes(b"fictional tampering")
                    with self.assertRaises(bundles.BundleError):
                        store.resolve()

    def test_diagnostics_are_fixed_codes_and_never_serialize_exception_text(self):
        malicious = ValueError("fictional-token C:\\private\\map.json task title")
        line = handoff.diagnostic("todo-fetch", malicious)
        self.assertEqual(line, "HANDOFF_DIAGNOSTIC stage=todo-fetch reason=invalid-source")
        for secret in ("fictional-token", "C:\\private", "task title"):
            self.assertNotIn(secret, line)
        self.assertEqual(handoff.diagnostic("ideas-fetch", KeyboardInterrupt("private")),
                         "HANDOFF_DIAGNOSTIC stage=ideas-fetch reason=interrupted")
        self.assertEqual(handoff.diagnostic(
            "todo-fetch", handoff.dry.ImportErrorSafe("private url and token", reason="authentication")),
            "HANDOFF_DIAGNOSTIC stage=todo-fetch reason=authentication")
        self.assertEqual(handoff.diagnostic(
            "todo-fetch", handoff.dry.ImportErrorSafe("private", reason="http-status")),
            "HANDOFF_DIAGNOSTIC stage=todo-fetch reason=http-status")
        self.assertEqual(handoff.diagnostic(
            "configuration", bundles.BundleError("private", stage="lock",
                                                  reason="unsafe-permissions")),
            "HANDOFF_DIAGNOSTIC stage=lock reason=unsafe-permissions")
        self.assertEqual(handoff.diagnostic(
            "configuration", bundles.BundleError("private", stage="lock",
                                                  reason="lock-busy")),
            "HANDOFF_DIAGNOSTIC stage=lock reason=lock-busy")

    def test_main_reports_only_content_free_startup_diagnostic(self):
        for stage in ("private-root", "lock"):
            class FakeStore:
                def __init__(self, path):
                    raise bundles.BundleError(
                        "fictional-token C:\\private\\secret", stage=stage,
                        reason="unsafe-permissions")

            output = text_io.StringIO()
            env = {"LOCALAPPDATA": self.tmp.name, "NOTION_TOKEN": "fictional-token"}
            with self.subTest(stage=stage), \
                    patch.dict(os.environ, env, clear=True), \
                    patch.object(handoff.bundles, "BundleStore", FakeStore), \
                    contextlib.redirect_stderr(output):
                code = handoff.main([])
            self.assertEqual(code, 1)
            self.assertEqual(output.getvalue().strip(),
                             f"HANDOFF_DIAGNOSTIC stage={stage} reason=unsafe-permissions")
            self.assertNotIn("fictional-token", output.getvalue())
            self.assertNotIn("C:\\private", output.getvalue())

    def test_missing_local_configuration_has_fixed_diagnostic(self):
        output = text_io.StringIO()
        with patch.dict(os.environ, {}, clear=True), contextlib.redirect_stderr(output):
            code = handoff.main([])
        self.assertEqual(code, 2)
        self.assertEqual(output.getvalue().strip(),
                         "HANDOFF_DIAGNOSTIC stage=configuration reason=missing-config")

    def test_initial_todo_schema_failures_emit_stage_and_safe_reason(self):
        class SchemaFixture(Opener):
            def open(self, request, timeout):
                if urlsplit(request.full_url).path.endswith(handoff.content.SOURCE_PATH):
                    return Response({"private": "fictional"})
                return super().open(request, timeout)

        class Unauthorized(Opener):
            def open(self, request, timeout):
                raise HTTPError("https://invalid.example/private", 401, "PRIVATE", {}, None)

        with bundles.BundleStore(self.private) as store:
            stages = []
            with self.assertRaises(handoff.dry.ImportErrorSafe) as caught:
                self.run_handoff(store, opener=SchemaFixture(),
                                 console=(io.StringIO(""), io.StringIO()), on_stage=stages.append)
            self.assertEqual(stages[-1], "todo-schema")
            self.assertEqual(handoff.diagnostic(stages[-1], caught.exception),
                             "HANDOFF_DIAGNOSTIC stage=todo-schema reason=invalid-source")

            stages.clear()
            with self.assertRaises(handoff.dry.ImportErrorSafe) as caught:
                self.run_handoff(store, opener=Unauthorized(),
                                 console=(io.StringIO(""), io.StringIO()), on_stage=stages.append)
            self.assertEqual(stages[-1], "todo-schema")
            self.assertEqual(handoff.diagnostic(stages[-1], caught.exception),
                             "HANDOFF_DIAGNOSTIC stage=todo-schema reason=authentication")


if __name__ == "__main__":
    unittest.main()
