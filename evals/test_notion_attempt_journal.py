"""Synthetic offline tests for protected import attempt evidence."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notion_attempt_journal as journal

T1 = "2040-01-01T10:00:00+00:00"
T2 = "2040-01-01T11:00:00+00:00"
T3 = "2040-01-01T12:00:00+00:00"
DIGEST = "a" * 64


def opener(path, *, writable, max_bytes):
    return os.open(path, os.O_RDWR | os.O_BINARY)


@unittest.skipUnless(os.name == "nt", "Windows file locking")
class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "journal"
        self.path.touch()
        self.patcher = patch.object(journal, "open_private", side_effect=opener)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_running_then_success_and_failed_attempt_preserve_success(self):
        with journal.Journal(self.path) as state:
            run = state.start(T1)
            self.assertEqual(state.state["run"]["status"], "running")
            state.finish(run, T2, inventory_sha256=DIGEST)
            previous = state.state["last_success"].copy()
        with journal.Journal(self.path) as state:
            run = state.start(T3)
            self.assertEqual(state.state["last_success"], previous)
            state.finish(run, T3)
            self.assertEqual(state.state["run"]["status"], "failed")
            self.assertEqual(state.state["last_success"], previous)
        self.assertNotIn("Fictional private", self.path.read_text(encoding="utf-8"))

    def test_interrupted_attempt_remains_running_and_bad_input_fails_closed(self):
        with journal.Journal(self.path) as state:
            state.start(T1)
        with journal.Journal(self.path) as state:
            self.assertEqual(state.state["run"]["status"], "running")
            with self.assertRaises(journal.JournalError):
                state.finish("00000000-0000-0000-0000-000000000000", T2, inventory_sha256=DIGEST)
        self.path.write_bytes(b'{"schema_version":1,"run":')
        with self.assertRaises(journal.JournalError):
            with journal.Journal(self.path):
                pass

    def test_failure_does_not_accept_invalid_success_digest_or_time(self):
        with journal.Journal(self.path) as state:
            run = state.start(T2)
            for timestamp, digest in ((T1, DIGEST), (T3, "invalid"), (T3, None)):
                if digest is None:
                    continue
                with self.subTest(timestamp=timestamp), self.assertRaises(journal.JournalError):
                    state.finish(run, timestamp, inventory_sha256=digest)
            self.assertEqual(state.state["run"]["status"], "running")

    def test_exclusive_lock_refuses_concurrent_attempt(self):
        with journal.Journal(self.path) as first:
            first.start(T1)
            with self.assertRaises(journal.JournalError):
                with journal.Journal(self.path):
                    pass


if __name__ == "__main__":
    unittest.main()
