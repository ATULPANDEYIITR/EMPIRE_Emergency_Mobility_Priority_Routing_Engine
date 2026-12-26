import sqlite3
import tempfile
import unittest
from pathlib import Path

from empire.maintenance import backup_database, check_database, checkpoint_database
from empire.store import ScenarioStore


class DatabaseMaintenanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.source = self.root / "source.sqlite3"
        self.store = ScenarioStore(self.source)

    def tearDown(self):
        self.directory.cleanup()

    def test_integrity_check_reports_schema_and_page_counts(self):
        result = check_database(self.source)
        self.assertEqual(result["integrity"], "ok")
        self.assertEqual(result["schema_version"], 4)
        self.assertGreater(result["page_count"], 0)

    def test_checkpoint_rejects_invalid_mode(self):
        with self.assertRaises(ValueError):
            checkpoint_database(self.source, "DELETE")

    def test_checkpoint_reports_frame_counts(self):
        result = checkpoint_database(self.source, "PASSIVE")
        self.assertEqual(result["mode"], "PASSIVE")
        self.assertGreaterEqual(result["log_frames"], 0)

    def test_backup_uses_consistent_copy(self):
        created = self.store.create_scenario(
            "Backup scenario", {"nodes": ["A"], "roads": [], "requests": []}
        )
        backup = self.root / "backups" / "empire.sqlite3"
        result = backup_database(self.source, backup)
        self.assertEqual(result["integrity"], "ok")
        copy = ScenarioStore(backup)
        self.assertEqual(copy.get_scenario(created["id"])["name"], "Backup scenario")

    def test_backup_refuses_overwrite_by_default(self):
        backup = self.root / "existing.sqlite3"
        backup.write_bytes(b"keep-me")
        with self.assertRaises(FileExistsError):
            backup_database(self.source, backup)
        self.assertEqual(backup.read_bytes(), b"keep-me")

    def test_backup_can_explicitly_overwrite(self):
        backup = self.root / "replace.sqlite3"
        backup.write_bytes(b"old")
        result = backup_database(self.source, backup, overwrite=True)
        self.assertEqual(result["integrity"], "ok")

    def test_backup_rejects_same_source_and_destination(self):
        with self.assertRaises(ValueError):
            backup_database(self.source, self.source)

    def test_integrity_check_requires_existing_file(self):
        with self.assertRaises(FileNotFoundError):
            check_database(self.root / "missing.sqlite3")


if __name__ == "__main__":
    unittest.main()
