"""Fictional, offline tests for private alias suggestions."""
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


def mapping(*entries):
    return {"schema_version": 1, "mappings": [{"name": name, "alias": alias} for name, alias in entries]}


class AliasTests(unittest.TestCase):
    def test_blank_placeholders_are_not_matches(self):
        private_map = aliases.validate_map(
            mapping(("", "ZZ"), (" \t\n", "YY"), ("Fictional Person", "ZZ")), {"ZZ", "YY"})
        self.assertEqual(private_map, (("Fictional Person", "ZZ"),))
        self.assertEqual(aliases.suggest("Fictional Person met Unknown", private_map),
                         {"status": "proposed", "text": "ZZ met Unknown", "review_required": True})
        empty = aliases.validate_map(mapping(("", "ZZ"), ("\u2003", "YY")), {"ZZ", "YY"})
        self.assertEqual(empty, ())
        self.assertEqual(aliases.suggest("Unknown name", empty),
                         {"status": "proposed", "text": "Unknown name", "review_required": True})

    def test_invalid_or_malformed_placeholders_are_rejected(self):
        for value in (mapping(("", "UNKNOWN")), mapping((" ", "")),
                      mapping((None, "ZZ")), {"schema_version": 1, "mappings": [{"name": ""}]}):
            with self.subTest(value=value), self.assertRaises(aliases.AliasMapError):
                aliases.validate_map(value, {"ZZ"})

    def test_normalization_and_boundaries_always_require_review(self):
        private_map = aliases.validate_map(mapping(("Ａｌｅｘ", "ZZ"), ("Robin", "YY")), {"ZZ", "YY"})
        result = aliases.suggest("ALEX met robin; Alexander met an unknown person.", private_map)
        self.assertEqual(result, {"status": "proposed",
                                  "text": "ZZ met YY; Alexander met an unknown person.",
                                  "review_required": True})
        self.assertTrue(aliases.suggest("Unknown person mentioned.", private_map)["review_required"])

    def test_conflicting_or_overlapping_names_fail_closed(self):
        with self.assertRaisesRegex(aliases.AliasMapError, "Ambiguous"):
            aliases.validate_map(mapping(("Alex", "ZZ"), ("ＡＬＥＸ", "YY")), {"ZZ", "YY"})
        private_map = aliases.validate_map(mapping(("Alex", "ZZ"), ("Alex Smith", "YY")), {"ZZ", "YY"})
        self.assertEqual(aliases.suggest("Alex Smith spoke", private_map),
                         {"status": "ambiguous", "text": None, "review_required": True})

    def test_same_alias_overlaps_merge_without_changing_word_boundaries(self):
        private_map = aliases.validate_map(
            mapping(("Ａｌｅｘ", "ZZ"), ("Alex Smith", "ZZ"), ("Smith Jones", "ZZ")), {"ZZ"})
        self.assertEqual(aliases.suggest("ＡＬＥＸ SMITH Jones and alex; Alexander", private_map),
                         {"status": "proposed", "text": "ZZ and ZZ; Alexander", "review_required": True})

    def test_overlapping_repeated_name_occurrences_are_all_considered(self):
        same = aliases.validate_map(mapping(("A A", "ZZ")), {"ZZ"})
        self.assertEqual(aliases.suggest("A A A", same)["text"], "ZZ")
        conflicting = aliases.validate_map(mapping(("A A", "ZZ"), ("A", "YY")), {"ZZ", "YY"})
        self.assertEqual(aliases.suggest("A A A", conflicting),
                         {"status": "ambiguous", "text": None, "review_required": True})

    def test_conflict_with_nested_match_is_not_hidden_by_long_match(self):
        private_map = aliases.validate_map(
            mapping(("Alex Smith Jones", "ZZ"), ("Alex", "ZZ"), ("Smith Jones", "YY")), {"ZZ", "YY"})
        self.assertEqual(aliases.suggest("alex SMITH Jones", private_map),
                         {"status": "ambiguous", "text": None, "review_required": True})

    def test_invalid_map_is_rejected_without_exposing_values(self):
        cases = [
            mapping(("FICTIONAL PRIVATE", "UNKNOWN")),
            mapping(("FICTIONAL PRIVATE\n", "ZZ")),
            mapping(("Fictional\u200b", "ZZ")),
            {"schema_version": True, "mappings": []},
            {"schema_version": 1, "mappings": [], "extra": "FICTIONAL PRIVATE"},
        ]
        for case in cases:
            with self.subTest(case=case):
                with self.assertRaises(aliases.AliasMapError) as error:
                    aliases.validate_map(case, {"ZZ"})
                self.assertNotIn("FICTIONAL PRIVATE", str(error.exception))

    def test_duplicate_json_keys_and_oversized_content_fail(self):
        with self.assertRaises(aliases.AliasMapError):
            json.loads('{"mappings": [], "mappings": []}', object_pairs_hook=aliases._unique_pairs)
        with self.assertRaises(aliases.AliasMapError):
            aliases.suggest("x" * (aliases.MAX_TEXT + 1), ())

    def test_actual_windows_private_file_and_insecure_acl(self):
        if os.name != "nt":
            self.skipTest("Windows ACL verification")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "map.json"
            path.write_text(json.dumps(mapping(("Fictional", "ZZ"))), encoding="utf-8")
            command = (
                "$sid=[System.Security.Principal.WindowsIdentity]::GetCurrent().User; "
                "$acl=[System.IO.File]::GetAccessControl($env:FIXTURE_PATH); "
                "$acl.SetAccessRuleProtection($true,$false); $acl.SetOwner($sid); "
                "$r=[System.Security.AccessControl.FileSystemAccessRule]::new($sid,'FullControl','Allow'); "
                "$acl.AddAccessRule($r); [System.IO.File]::SetAccessControl($env:FIXTURE_PATH,$acl)"
            )
            result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                                    env={**os.environ, "FIXTURE_PATH": str(path)}, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace").replace(str(path), "[fixture]"))
            private_map = aliases.load_map(path, {"ZZ"})
            self.assertEqual(aliases.suggest("Fictional", private_map)["text"], "ZZ")
            command = (
                "$acl=[System.IO.File]::GetAccessControl($env:FIXTURE_PATH); "
                "$sid=[System.Security.Principal.SecurityIdentifier]::new('S-1-1-0'); "
                "$r=[System.Security.AccessControl.FileSystemAccessRule]::new($sid,'Read','Allow'); "
                "$acl.AddAccessRule($r); [System.IO.File]::SetAccessControl($env:FIXTURE_PATH,$acl)"
            )
            result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
                                    env={**os.environ, "FIXTURE_PATH": str(path)}, capture_output=True)
            self.assertEqual(result.returncode, 0, "Failed to create unsafe ACL fixture")
            with self.assertRaisesRegex(aliases.AliasMapError, "permissions"):
                aliases.load_map(path, {"ZZ"})

    def test_unsafe_locations_are_rejected_before_map_read(self):
        if os.name != "nt":
            self.skipTest("Windows location verification")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "map.json"
            path.write_text("FICTIONAL PRIVATE", encoding="utf-8")
            with patch.object(aliases, "_outside_repositories", return_value=False), \
                    patch.object(aliases, "_windows_private_handle") as check:
                with self.assertRaisesRegex(aliases.AliasMapError, "location"):
                    aliases.load_map(path, {"ZZ"})
                check.assert_not_called()
            repo = Path(temp) / "other-repo"
            repo.mkdir()
            (repo / ".git").touch()
            self.assertFalse(aliases._outside_repositories(repo / "map.json"))
            link = Path(temp) / "other-link.json"
            os.link(path, link)
            with self.assertRaisesRegex(aliases.AliasMapError, "location"):
                aliases.load_map(path, {"ZZ"})
        with self.assertRaises(aliases.AliasMapError):
            aliases.load_map(Path("relative.json"), {"ZZ"})


if __name__ == "__main__":
    unittest.main()
