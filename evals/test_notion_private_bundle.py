"""Synthetic Windows filesystem tests for protected bundle publication."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notion_private_bundle as bundle

T1 = "2040-01-01T10:00:00+00:00"
T2 = "2040-01-01T11:00:00+00:00"
T3 = "2040-01-01T12:00:00+00:00"
T4 = "2040-01-01T13:00:00+00:00"


def clock(start, finish):
    values = iter((start, finish))
    return lambda: next(values, finish)


@unittest.skipUnless(os.name == "nt", "Windows protected ACLs")
class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private"
        bundle._new_dir(self.root)

    def documented_acl_root(self, name):
        root = Path(self.temp.name) / name
        root.mkdir()
        identity = subprocess.check_output(
            ["whoami", "/user", "/fo", "csv", "/nh"], text=True).strip()
        sid = next(csv.reader([identity]))[-1]
        subprocess.run(["icacls", str(root), "/inheritance:r", "/grant:r",
                        f"*{sid}:(OI)(CI)F"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["icacls", str(root), "/setowner", f"*{sid}"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return root

    def test_inheritable_snapshot_folder_keeps_new_files_user_only(self):
        root = self.root / "snapshot"
        bundle._new_dir(root, inheritable=True)
        path = root / "probe"
        path.touch()
        script = (
            "$a=Get-Acl -LiteralPath $args[0];"
            "$s=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;"
            "$r=@($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier]) | "
            "Where-Object { $_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Value -ne $s });"
            "if($a.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $s -or $r.Count -ne 0)"
            "{exit 1}"
        )
        result = subprocess.run(["powershell", "-NoProfile", "-Command", script, str(path)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        self.assertEqual(result.returncode, 0)

    def test_publishes_and_resolves_exact_pair(self):
        with bundle.BundleStore(self.root) as store:
            success = store.publish(b'{"fictional":"payload"}', b'{"fictional":"policy"}',
                                    clock=clock(T1, T2))
            state, pair = store.resolve()
            self.assertEqual(pair, (b'{"fictional":"payload"}', b'{"fictional":"policy"}'))
            self.assertEqual(state["last_success"], success)
            self.assertEqual(state["latest_attempt"]["status"], "success")

    def test_move_retries_only_transient_windows_errors(self):
        kernel = unittest.mock.Mock()
        kernel.MoveFileExW.side_effect = [False, True]
        with patch.object(bundle, "_windows", return_value=(kernel, None, None, None)), \
                patch.object(bundle.ctypes, "get_last_error", return_value=5), \
                patch.object(bundle.time, "sleep") as sleep:
            bundle._move(self.root / "a", self.root / "b", replace=True)
            self.assertEqual(kernel.MoveFileExW.call_count, 2)
            sleep.assert_called_once()
        kernel.MoveFileExW.reset_mock(side_effect=True)
        kernel.MoveFileExW.return_value = False
        with patch.object(bundle, "_windows", return_value=(kernel, None, None, None)), \
                patch.object(bundle.ctypes, "get_last_error", return_value=87), \
                patch.object(bundle.time, "sleep") as sleep:
            with self.assertRaises(bundle.BundleError):
                bundle._move(self.root / "a", self.root / "b", replace=True)
            sleep.assert_not_called()
            self.assertEqual(kernel.MoveFileExW.call_count, 1)

    def test_each_failed_write_or_swap_preserves_previous_pair(self):
        stages = ("running:write", "running:swap", "payload:write", "payload:swap",
                  "policy:write", "policy:swap", "success:write", "success:swap")
        for stage in stages:
            with self.subTest(stage=stage):
                root = self.root / str(stages.index(stage))
                bundle._new_dir(root)
                with bundle.BundleStore(root) as store:
                    old = store.publish(b"old payload", b"old policy", clock=clock(T1, T2))

                def fail(current):
                    if current == stage:
                        raise bundle.BundleError("injected")

                with bundle.BundleStore(root, checkpoint=fail) as store:
                    with self.assertRaises(bundle.BundleError):
                        store.publish(b"new payload", b"new policy", clock=clock(T3, T4))
                    state, pair = store.resolve()
                    self.assertEqual(state["last_success"], old)
                    self.assertEqual(pair, (b"old payload", b"old policy"))
                    self.assertIn(state["latest_attempt"]["status"], {"success", "failed", "running"})

    def test_failure_to_record_failure_leaves_running_and_previous_success(self):
        with bundle.BundleStore(self.root) as store:
            old = store.publish(b"old", b"policy", clock=clock(T1, T2))

        def fail(stage):
            if stage in {"policy:write", "failure:swap"}:
                raise bundle.BundleError("injected")

        with bundle.BundleStore(self.root, checkpoint=fail) as store:
            with self.assertRaises(bundle.BundleError):
                store.publish(b"new", b"new policy", clock=clock(T3, T4))
            state, pair = store.resolve()
            self.assertEqual(state["last_success"], old)
            self.assertEqual(state["latest_attempt"]["status"], "running")
            self.assertEqual(pair, (b"old", b"policy"))
        with bundle.BundleStore(self.root) as store:
            self.assertTrue(store.mark_interrupted(T4))
            state, pair = store.resolve()
            self.assertEqual(state["latest_attempt"]["status"], "interrupted")
            self.assertEqual(state["last_success"], old)
            self.assertEqual(pair, (b"old", b"policy"))
            self.assertFalse(store.mark_interrupted(T4))

    def test_tampering_with_artifact_is_not_resolved(self):
        with bundle.BundleStore(self.root) as store:
            success = store.publish(b"payload", b"policy", clock=clock(T1, T2))
            path = self.root / success["run_id"] / "payload.json"
            path.write_bytes(b"other")
            with self.assertRaises(bundle.BundleError):
                store.resolve()

    def test_invalid_manifest_is_not_treated_as_missing(self):
        with bundle.BundleStore(self.root) as store:
            store.publish(b"payload", b"policy", clock=clock(T1, T2))
            state = self.root / "state.json"
            data = json.loads(state.read_bytes())
            data["last_success"]["payload_path"] = "..\\payload.json"
            state.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(bundle.BundleError):
                store.resolve()

    def test_partial_artifact_write_preserves_committed_pair(self):
        with bundle.BundleStore(self.root) as store:
            old = store.publish(b"old", b"policy", clock=clock(T1, T2))
            write = bundle._write_new
            calls = 0

            def partial(path, data):
                nonlocal calls
                calls += 1
                if calls == 3:  # Running state, payload, then policy.
                    write(path, data[:1])
                    raise bundle.BundleError("injected partial write")
                return write(path, data)

            with patch.object(bundle, "_write_new", side_effect=partial):
                with self.assertRaises(bundle.BundleError):
                    store.publish(b"new", b"new policy", clock=clock(T3, T4))
            state, pair = store.resolve()
            self.assertEqual(state["last_success"], old)
            self.assertEqual(state["latest_attempt"]["status"], "failed")
            self.assertEqual(pair, (b"old", b"policy"))

    def test_interruption_never_commits_partial_pair(self):
        for stage in ("payload:write", "payload:swap", "policy:write", "policy:swap",
                      "success:write", "success:swap"):
            with self.subTest(stage=stage):
                root = self.root / ("crash-" + stage.replace(":", "-"))
                bundle._new_dir(root)
                with bundle.BundleStore(root) as store:
                    old = store.publish(b"old", b"old policy", clock=clock(T1, T2))

                def interrupt(current):
                    if current == stage:
                        raise KeyboardInterrupt

                with bundle.BundleStore(root, checkpoint=interrupt) as store:
                    with self.assertRaises(KeyboardInterrupt):
                        store.publish(b"new", b"new policy", clock=clock(T3, T4))
                with bundle.BundleStore(root) as store:
                    state, pair = store.resolve()
                    self.assertEqual(state["last_success"], old)
                    self.assertEqual(state["latest_attempt"]["status"], "running")
                    self.assertEqual(pair, (b"old", b"old policy"))

    def test_partial_manifest_write_does_not_replace_committed_pair(self):
        for failed_call in (1, 4):
            with self.subTest(failed_call=failed_call):
                root = self.root / ("partial-" + str(failed_call))
                bundle._new_dir(root)
                with bundle.BundleStore(root) as store:
                    old = store.publish(b"old", b"policy", clock=clock(T1, T2))
                    original = bundle._write_new
                    calls = 0

                    def partial(path, data):
                        nonlocal calls
                        calls += 1
                        if calls == failed_call:
                            original(path, data[:1])
                            raise bundle.BundleError("injected partial write")
                        return original(path, data)

                    with patch.object(bundle, "_write_new", side_effect=partial):
                        with self.assertRaises(bundle.BundleError):
                            store.publish(b"new", b"new policy", clock=clock(T3, T4))
                    state, pair = store.resolve()
                    self.assertEqual(state["last_success"], old)
                    self.assertEqual(pair, (b"old", b"policy"))

    def test_hardlinked_artifact_is_rejected(self):
        with bundle.BundleStore(self.root) as store:
            success = store.publish(b"payload", b"policy", clock=clock(T1, T2))
            source = self.root / success["run_id"] / "payload.json"
            os.link(source, self.root / "other-link")
            with self.assertRaises(bundle.BundleError):
                store.resolve()

    def test_existing_run_directory_is_never_reused(self):
        with bundle.BundleStore(self.root) as store:
            old = store.publish(b"old", b"policy", clock=clock(T1, T2))
            with patch.object(bundle.uuid, "uuid4", return_value=uuid.UUID(old["run_id"])):
                with self.assertRaises(bundle.BundleError):
                    store.publish(b"new", b"new policy", clock=clock(T3, T4))
            state, pair = store.resolve()
            self.assertEqual(state["last_success"], old)
            self.assertEqual(pair, (b"old", b"policy"))

    def test_reparse_artifact_is_rejected(self):
        with bundle.BundleStore(self.root) as store:
            success = store.publish(b"payload", b"policy", clock=clock(T1, T2))
            artifact = self.root / success["run_id"] / "payload.json"
            target = self.root / success["run_id"] / "receiver-policy.json"
            artifact.unlink()
            try:
                os.symlink(target, artifact)
            except OSError:
                self.skipTest("Creating a symlink requires Windows developer privileges")
            with self.assertRaises(bundle.BundleError):
                store.resolve()

    def test_detected_reparse_attribute_is_rejected_without_symlink_privilege(self):
        with bundle.BundleStore(self.root) as store:
            success = store.publish(b"payload", b"policy", clock=clock(T1, T2))
            artifact = self.root / success["run_id"] / "payload.json"
            original = os.stat

            def reparse(path, *args, **kwargs):
                result = original(path, *args, **kwargs)
                if Path(path) == artifact:
                    return types.SimpleNamespace(st_mode=result.st_mode,
                                                 st_file_attributes=result.st_file_attributes | 0x400)
                return result

            with patch.object(bundle.os, "stat", side_effect=reparse):
                with self.assertRaises(bundle.BundleError):
                    store.resolve()

    def test_unprotected_root_and_concurrent_access_are_rejected(self):
        unsafe = Path(self.temp.name) / "inherited"
        unsafe.mkdir()
        with self.assertRaises(bundle.BundleError) as rejected_root:
            with bundle.BundleStore(unsafe):
                pass
        self.assertEqual(rejected_root.exception.stage, "private-root")
        with bundle.BundleStore(self.root):
            with self.assertRaises(bundle.BundleError) as concurrent:
                with bundle.BundleStore(self.root):
                    pass
            self.assertEqual(concurrent.exception.stage, "lock")
            self.assertEqual(concurrent.exception.reason, "lock-busy")
        with self.assertRaises(bundle.BundleError):
            bundle.BundleStore(self.root).resolve()
        (self.root / ".git").mkdir()
        with self.assertRaises(bundle.BundleError):
            with bundle.BundleStore(self.root):
                pass

    def test_inherited_empty_lock_is_repaired_on_exclusive_owned_handle(self):
        root = self.documented_acl_root("documented-acl")
        lock = root / "lock"
        lock.touch()

        with bundle.BundleStore(root) as store:
            os.lseek(store.lock_fd, 0, os.SEEK_SET)
            self.assertEqual(os.read(store.lock_fd, 2), b"\0")
            bundle._verify_fd(store.lock_fd, lock)

    def test_noncanonical_inherited_lock_is_not_repaired_or_overwritten(self):
        root = self.documented_acl_root("noncanonical-lock")
        lock = root / "lock"
        lock.write_bytes(b"not-a-lock")
        before = lock.read_bytes()

        with self.assertRaises(bundle.BundleError) as rejected:
            with bundle.BundleStore(root):
                pass
        self.assertEqual(rejected.exception.stage, "lock")
        self.assertEqual(rejected.exception.reason, "unsafe-permissions")
        self.assertEqual(lock.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
