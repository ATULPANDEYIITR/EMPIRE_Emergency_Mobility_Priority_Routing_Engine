import tempfile
import unittest
from pathlib import Path

from empire.store import ScenarioStore


class ScenarioStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = ScenarioStore(Path(self.directory.name) / "scenarios.sqlite3")

    def tearDown(self):
        self.directory.cleanup()

    def create(self, name):
        return self.store.create_scenario(name, {"nodes": ["A"], "roads": [], "requests": []})

    def test_create_get_update_delete_round_trip(self):
        created = self.create("Training")
        loaded = self.store.get_scenario(created["id"])
        self.assertEqual(loaded["name"], "Training")
        self.assertEqual(loaded["scenario"]["nodes"], ["A"])

        updated = self.store.update_scenario(
            created["id"], "Updated", {"nodes": ["B"], "roads": [], "requests": []}
        )
        self.assertEqual(updated["name"], "Updated")
        self.assertEqual(updated["scenario"]["nodes"], ["B"])
        self.assertTrue(self.store.delete_scenario(created["id"]))
        self.assertIsNone(self.store.get_scenario(created["id"]))
        self.assertFalse(self.store.delete_scenario(created["id"]))

    def test_list_uses_bounded_pages(self):
        for name in ("A", "B", "C", "D"):
            self.create(name)
        first = self.store.list_scenarios(limit=2, offset=0)
        second = self.store.list_scenarios(limit=2, offset=2)
        self.assertEqual(len(first), 2)
        self.assertEqual(len(second), 2)
        self.assertEqual(
            {item["id"] for item in first}.intersection(item["id"] for item in second),
            set(),
        )
        self.assertEqual(self.store.count_scenarios(), 4)

    def test_name_search_is_case_insensitive(self):
        self.create("Central Hospital Response")
        self.create("Airport Drill")
        matches = self.store.list_scenarios(query="hospital")
        self.assertEqual([item["name"] for item in matches], ["Central Hospital Response"])
        self.assertEqual(self.store.count_scenarios("hospital"), 1)

    def test_search_wildcards_are_treated_as_literal_text(self):
        self.create("Road 100% closed")
        self.create("Road 1000 closed")
        matches = self.store.list_scenarios(query="100%")
        self.assertEqual([item["name"] for item in matches], ["Road 100% closed"])

    def test_page_bounds_are_validated(self):
        for kwargs in ({"limit": 0}, {"limit": 101}, {"limit": True}, {"offset": -1}, {"offset": True}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    self.store.list_scenarios(**kwargs)

    def test_empty_search_is_treated_as_no_filter(self):
        self.create("One")
        self.create("Two")
        self.assertEqual(self.store.count_scenarios("   "), 2)


if __name__ == "__main__":
    unittest.main()
