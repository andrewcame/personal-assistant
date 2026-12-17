"""Fictional tests for the offline private snapshot exporter."""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import notion_content_import as content
import notion_local_review as review
import notion_snapshot_export
from test_notion_content_import import CARD_A, CARD_B, MAP, Opener, card


class SnapshotExportTests(unittest.TestCase):
    def test_manifest_keeps_health_unknown_and_policy_inline(self):
        payload = Path("C:/private/personal-v4.json").resolve()
        policy = {"input_mode": "reviewed-private-snapshot-v4", "text_sha256": {}}
        manifest = notion_snapshot_export._manifest(payload, policy, "2040-01-15T11:00:00+00:00")
        self.assertEqual(manifest["schema_version"], "private-dashboard-1")
        self.assertFalse(manifest["synthetic"])
        personal = manifest["domains"]["personal"]
        self.assertEqual(personal["payload_path"], str(payload))
        self.assertEqual(personal["display_policy"], policy)
        self.assertEqual(personal["health"], {
            "execution": "pending", "status": "unknown", "attempted_at": None,
            "last_success_at": None, "message": "integration_pending",
        })
        for domain in ("team", "sre", "tests"):
            self.assertIsNone(manifest["domains"][domain]["payload_path"])
            self.assertIsNone(manifest["domains"][domain]["display_policy"])
            self.assertEqual(manifest["domains"][domain]["health"], personal["health"])

    def test_artifact_encoder_is_bounded_and_rejects_non_json_values(self):
        self.assertEqual(notion_snapshot_export._encoded({"ok": True}), b'{"ok":true}')
        with self.assertRaises(ValueError):
            notion_snapshot_export._encoded({"not_json": float("nan")})

    def test_refresh_and_auth_fallback_keep_only_attested_content_in_private_artifacts(self):
        source = content.card_data(card(CARD_A, ["BLOCKED"]))
        record = content.record_for("todo_card", CARD_A, source,
                                    content.transform(source, MAP), MAP)
        store = {"schema_version": 1, "approvals": [{**record, "attestation": review.ATTESTATION}]}
        cached = {"schema_version": 1, "status": "complete", "to_do_scope": "open",
                  "cards": [{"id": CARD_A, "review_status": "approved",
                             "content": content.transform(source, MAP),
                             "description": {"content": "UNREVIEWED SECRET"}}],
                  "ideas": [], "ideas_status": "not_read_deferred"}
        fictional_v2 = json.loads((Path(__file__).parent / "fixtures" /
                                   "overview-private-v2.json").read_text(encoding="utf-8"))
        for row in fictional_v2["plan"]["items"]:
            row["title"] = {"status": "pending", "text": None}
            for step in row["steps"] or []:
                step["description"] = {"status": "pending", "text": None}
        for row in fictional_v2["upcoming"]["items"]:
            row["text"] = {"status": "pending", "text": None}
        for row in fictional_v2["signals"]["items"]:
            row["title"] = {"status": "pending", "text": None}
        clock = lambda: dt.datetime(2040, 1, 15, 11, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            map_path, approval_path = root / "map", root / "approval"
            with patch.object(notion_snapshot_export, "_verify_private_root"), \
                    patch.object(notion_snapshot_export.review, "allowed_aliases", return_value={"ZZ"}), \
                    patch.object(notion_snapshot_export.aliases, "load_map", return_value=MAP), \
                    patch.object(notion_snapshot_export.review, "load_approval_store", return_value=store), \
                    patch.object(notion_snapshot_export, "_read_inventory", return_value=cached), \
                    patch.object(notion_snapshot_export.overview_private, "build", return_value=fictional_v2), \
                    patch.object(notion_snapshot_export.bundles, "_new_dir",
                                 side_effect=lambda path, **kwargs: path.mkdir()), \
                    patch.object(notion_snapshot_export.bundles, "_write_new",
                                 side_effect=lambda path, data: path.write_bytes(data)):
                for token, expected in (("", "auth_required"), ("fictional-token", "refreshed")):
                    opener = Opener()
                    name, count, ideas_count, ideas_status, status = notion_snapshot_export._export(
                        root, map_path, approval_path, now=clock, refresh_token=token, opener=opener)
                    self.assertEqual((count, ideas_count, ideas_status, status),
                                     (1, 0, "deferred", expected))
                    output = root / name
                    saved = json.loads((output / "saved-inventory.json").read_text(encoding="ascii"))
                    self.assertNotIn("UNREVIEWED SECRET", json.dumps(saved))
                    self.assertTrue(all("description" not in row for row in saved["cards"]))
                    self.assertEqual(json.loads((output / "refresh-status.json").read_text())["status"], expected)
                    self.assertTrue((output / "manifest.json").is_file())
                    if token:
                        self.assertEqual(saved["cards"][1]["id"], CARD_B)
                        self.assertIsNone(saved["cards"][1]["content"])
                    else:
                        self.assertEqual(opener.requests, [])


if __name__ == "__main__":
    unittest.main()
