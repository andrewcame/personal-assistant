"""Fictional, offline tests for the standalone local review prototype."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import notion_alias_map as aliases
import notion_local_review as review

ITEM = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
OTHER_ITEM = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
ORIGINAL = "Fictional Person will review"
MAP = aliases.validate_map(
    {"schema_version": 1, "mappings": [{"name": "Fictional Person", "alias": "ZZ"}]}, {"ZZ"})


def opener(path, *, writable=False, max_bytes):
    return os.open(path, os.O_RDWR | os.O_BINARY)


class ReviewTests(unittest.TestCase):
    def test_bulk_attestations_are_distinct_and_ideas_only(self):
        record, _ = review.candidate("idea_group", ITEM, ORIGINAL, MAP)
        store = {"schema_version": 1, "approvals": [
            {**record, "attestation": dict(review.BULK_ATTESTATION)}]}
        self.assertTrue(review._approved(store, "idea_group", ITEM, ORIGINAL, MAP))
        store["approvals"][0]["kind"] = "todo_card"
        with self.assertRaises(review.ReviewError):
            review.validate_store(store)

    def test_bulk_store_preserves_existing_approvals(self):
        if os.name != "nt":
            self.skipTest("Windows file locking")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "approvals.json"
            path.touch()
            task, _ = review.candidate("todo_card", ITEM, ORIGINAL, MAP)
            idea, _ = review.candidate("idea_group", OTHER_ITEM, ORIGINAL, MAP)
            with patch.object(review, "open_private", side_effect=opener):
                review._record_approval(path, task)
                review._record_approvals(path, [idea], review.BULK_ATTESTATION)
                entries = review.load_approval_store(path)["approvals"]
            self.assertEqual([entry["attestation"] for entry in entries],
                             [review.ATTESTATION, review.BULK_ATTESTATION])
            self.assertNotIn(ORIGINAL, path.read_text(encoding="utf-8"))

    def test_filling_placeholder_invalidates_existing_approval(self):
        allowed = {"ZZ", "YY"}
        before = aliases.validate_map({"schema_version": 1, "mappings": [
            {"name": "Fictional Person", "alias": "ZZ"}, {"name": "", "alias": "YY"}]}, allowed)
        same = aliases.validate_map({"schema_version": 1, "mappings": [
            {"name": "Fictional Person", "alias": "ZZ"}, {"name": "  ", "alias": "YY"}]}, allowed)
        after = aliases.validate_map({"schema_version": 1, "mappings": [
            {"name": "Fictional Person", "alias": "ZZ"}, {"name": "Other Person", "alias": "YY"}]}, allowed)
        record, _ = review.candidate("task_title", ITEM, ORIGINAL, before)
        store = {"schema_version": 1, "approvals": [{**record, "attestation": dict(review.ATTESTATION)}]}
        self.assertEqual(review.mapping_revision(before), review.mapping_revision(same))
        self.assertTrue(review._approved(store, "task_title", ITEM, ORIGINAL, same))
        self.assertFalse(review._approved(store, "task_title", ITEM, ORIGINAL, after))

    def test_allowed_aliases_are_read_from_people_tables(self):
        fixture = """\
| Alias | Role | Area | Status | Notes |
|---|---|---|---|---|
| AC | Manager | QA | Current ||
| LMo | Lead | Engineering | Current | |
| CTTO | Executive | Exec | Current | |
| UKMD | Executive | Exec | Current | |
| Future9 | Role | Area | Current | |

| Alias | Role | Organisation | Status | Notes |
|---|---|---|---|---|
| JB | Engineer | External | Current | |

| Alias | Other |
|---|---|
| NotAnAlias | No |
"""
        with patch.object(Path, "read_text", return_value=fixture):
            self.assertEqual(review.allowed_aliases(), {"AC", "LMo", "CTTO", "UKMD", "Future9", "JB"})

    def test_alias_headers_and_unrelated_tables_do_not_create_aliases(self):
        for fixture in ("| Alias | Role | Area | Status | Notes |\n|---|---|---|---|---|\n",
                        "| Alias | Other |\n|---|---|\n| ZZ | Value |\n",
                        "| Alias | Role | Area | Status | Notes |\n|---|---|---|---|---|\n"
                        "| Alias | Role | Area | Status | Notes |\n"):
            with self.subTest(fixture=fixture), patch.object(Path, "read_text", return_value=fixture):
                with self.assertRaises(review.ReviewError):
                    review.allowed_aliases()

    def test_current_people_table_includes_four_character_role_aliases(self):
        self.assertTrue({"AC", "LMo", "CTTO", "UKMD"}.issubset(review.allowed_aliases()))
        self.assertNotIn("Alias", review.allowed_aliases())

    def test_explicit_approval_records_only_bound_digests_and_attestation(self):
        if os.name != "nt":
            self.skipTest("Windows file locking")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "approvals.json"
            path.touch()
            map_path = Path(temp) / "map.json"
            map_path.touch()
            local_output = io.StringIO()
            with patch.object(review, "open_private", side_effect=opener), \
                    patch.object(review, "load_map", return_value=MAP):
                result = review.review_and_record(path, map_path, {"ZZ"}, "task_title", ITEM, ORIGINAL,
                                                  io.StringIO("APPROVE\n"), local_output)
            self.assertTrue(result)
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn(ORIGINAL, raw)
            self.assertNotIn("Fictional Person", raw)
            self.assertNotIn("ZZ will review", raw)
            self.assertIn("Fictional Person", local_output.getvalue())
            store = json.loads(raw)
            self.assertEqual(store["approvals"][0]["attestation"], review.ATTESTATION)
            self.assertTrue(review._approved(store, "task_title", ITEM, ORIGINAL, MAP))
            self.assertFalse(review._approved(store, "task_title", ITEM, ORIGINAL + "!", MAP))
            self.assertFalse(review._approved(store, "task_title", OTHER_ITEM, ORIGINAL, MAP))
            self.assertFalse(review._approved(store, "idea_block", ITEM, ORIGINAL, MAP))
            changed_map = aliases.validate_map(
                {"schema_version": 1, "mappings": [{"name": "Fictional Person", "alias": "YY"}]}, {"YY"})
            self.assertFalse(review._approved(store, "task_title", ITEM, ORIGINAL, changed_map))
            unrelated_change = aliases.validate_map(
                {"schema_version": 1, "mappings": [
                    {"name": "Fictional Person", "alias": "ZZ"},
                    {"name": "Other Person", "alias": "YY"}]}, {"ZZ", "YY"})
            self.assertFalse(review._approved(store, "task_title", ITEM, ORIGINAL, unrelated_change))
            with patch.object(review, "open_private", side_effect=opener), \
                    patch.object(review, "load_map", return_value=MAP):
                self.assertTrue(review.approved(path, map_path, {"ZZ"}, "task_title", ITEM, ORIGINAL))

    def test_rejection_and_absent_input_never_write(self):
        for answer in ("no\n", "approve\n", "\n"):
            with self.subTest(answer=answer), patch.object(review, "_record_approval") as write, \
                    patch.object(review.os.path, "samefile", return_value=False), \
                    patch.object(review, "load_map", return_value=MAP):
                self.assertFalse(review.review_and_record(Path("ignored"), Path("map"), {"ZZ"},
                                                          "idea_block", ITEM, ORIGINAL,
                                                          io.StringIO(answer), io.StringIO()))
                write.assert_not_called()
        with patch.object(review, "_record_approval") as write, \
                patch.object(review.os.path, "samefile", return_value=False), \
                patch.object(review, "load_map", return_value=MAP), self.assertRaises(review.ReviewError):
            review.review_and_record(Path("ignored"), Path("map"), {"ZZ"}, "idea_block", ITEM, ORIGINAL,
                                     io.StringIO(), io.StringIO())
        write.assert_not_called()

    def test_a_hash_alone_or_forged_schema_is_not_approval(self):
        record, _ = review.candidate("task_title", ITEM, ORIGINAL, MAP)
        for entry in (record, {**record, "attestation": {"decision": "approved"}},
                      {**record, "attestation": {**review.ATTESTATION, "version": True}}):
            with self.subTest(entry=entry), self.assertRaises(review.ReviewError):
                review._approved({"schema_version": 1, "approvals": [entry]},
                                 "task_title", ITEM, ORIGINAL, MAP)
        self.assertFalse(review._approved({"schema_version": 1, "approvals": []},
                                          "task_title", ITEM, ORIGINAL, MAP))

    def test_rejects_ambiguous_names_control_sequences_and_invalid_ids(self):
        overlap = aliases.validate_map(
            {"schema_version": 1, "mappings": [
                {"name": "Fictional", "alias": "ZZ"},
                {"name": "Fictional Person", "alias": "YY"}]}, {"ZZ", "YY"})
        for text, mappings, item in ((ORIGINAL, overlap, ITEM),
                                     ("Hello\u001b[0m", MAP, ITEM),
                                     (ORIGINAL, MAP, "PRIVATE invalid")):
            with self.subTest(item=item), self.assertRaises(review.ReviewError) as error:
                review.candidate("task_title", item, text, mappings)
            self.assertNotIn("PRIVATE", str(error.exception))

    def test_malformed_store_fails_without_modifying_it(self):
        if os.name != "nt":
            self.skipTest("Windows file locking")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "approvals.json"
            map_path = Path(temp) / "map.json"
            map_path.touch()
            path.write_bytes(b'{"schema_version": 1, "approvals": [')
            before = path.read_bytes()
            with patch.object(review, "open_private", side_effect=opener), \
                    patch.object(review, "load_map", return_value=MAP):
                with self.assertRaises(review.ReviewError):
                    review.review_and_record(path, map_path, {"ZZ"}, "task_title", ITEM, ORIGINAL,
                                             io.StringIO("APPROVE\n"), io.StringIO())
            self.assertEqual(path.read_bytes(), before)

    def test_permission_failure_does_not_create_approval(self):
        with patch.object(review.os.path, "samefile", return_value=False), \
                patch.object(review, "load_map", return_value=MAP), \
                patch.object(review, "open_private", side_effect=aliases.AliasMapError("Permission denied")):
            with self.assertRaises(aliases.AliasMapError):
                review.review_and_record(Path("ignored"), Path("map"), {"ZZ"}, "task_title", ITEM, ORIGINAL,
                                         io.StringIO("APPROVE\n"), io.StringIO())

    def test_real_private_windows_approval_file_is_checked_on_write_and_read(self):
        if os.name != "nt":
            self.skipTest("Windows ACL verification")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "approvals.json"
            path.touch()
            map_path = Path(temp) / "map.json"
            map_path.write_text(json.dumps({"schema_version": 1, "mappings": [
                {"name": "Fictional Person", "alias": "ZZ"}]}), encoding="utf-8")
            command = (
                "$sid=[System.Security.Principal.WindowsIdentity]::GetCurrent().User; "
                "$acl=[System.IO.File]::GetAccessControl($env:FIXTURE_PATH); "
                "$acl.SetAccessRuleProtection($true,$false); $acl.SetOwner($sid); "
                "$r=[System.Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','Allow'); "
                "$acl.AddAccessRule($r); [System.IO.File]::SetAccessControl($env:FIXTURE_PATH,$acl)"
            )
            result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                                    env={**os.environ, "FIXTURE_PATH": str(path)}, capture_output=True)
            self.assertEqual(result.returncode, 0, "Failed to create private ACL fixture")
            result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                                    env={**os.environ, "FIXTURE_PATH": str(map_path)}, capture_output=True)
            self.assertEqual(result.returncode, 0, "Failed to create private map fixture")
            self.assertTrue(review.review_and_record(path, map_path, {"ZZ"}, "task_title", ITEM, ORIGINAL,
                                                     io.StringIO("APPROVE\n"), io.StringIO()))
            self.assertTrue(review.approved(path, map_path, {"ZZ"}, "task_title", ITEM, ORIGINAL))
            map_path.write_text(json.dumps({"schema_version": 1, "mappings": [
                {"name": "Fictional Person", "alias": "YY"}]}), encoding="utf-8")
            self.assertFalse(review.approved(path, map_path, {"YY"}, "task_title", ITEM, ORIGINAL))

    def test_map_change_during_review_cannot_record_approval(self):
        changed = aliases.validate_map(
            {"schema_version": 1, "mappings": [{"name": "Fictional Person", "alias": "YY"}]}, {"YY"})
        with patch.object(review.os.path, "samefile", return_value=False), \
                patch.object(review, "load_map", side_effect=[MAP, changed]), \
                patch.object(review, "_record_approval") as write, \
                self.assertRaisesRegex(review.ReviewError, "changed"):
            review.review_and_record(Path("ignored"), Path("map"), {"ZZ", "YY"},
                                     "task_title", ITEM, ORIGINAL, io.StringIO("APPROVE\n"), io.StringIO())
        write.assert_not_called()

    def test_sanitized_hash_is_not_interchangeable(self):
        record, sanitized = review.candidate("task_title", ITEM, ORIGINAL, MAP)
        forged = {**record, "sanitized_hash": review.digest(sanitized + " altered"),
                  "attestation": dict(review.ATTESTATION)}
        self.assertFalse(review._approved({"schema_version": 1, "approvals": [forged]},
                                          "task_title", ITEM, ORIGINAL, MAP))


if __name__ == "__main__":
    unittest.main()
