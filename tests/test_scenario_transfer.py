import json
import unittest

from empire.scenario_transfer import (
    EXPORT_SCHEMA_VERSION,
    ScenarioTransferError,
    export_scenario,
    import_scenario,
)

SAMPLE = {
    "nodes": ["A", "B"],
    "roads": [{"id": "R1", "source": "A", "target": "B", "travel_time_minutes": 2}],
    "requests": [],
}


class ScenarioTransferTests(unittest.TestCase):
    def test_export_import_round_trip(self):
        encoded = export_scenario("  Training  ", SAMPLE)
        name, scenario = import_scenario(encoded)
        self.assertEqual(name, "Training")
        self.assertEqual(scenario, SAMPLE)

    def test_export_declares_schema_version(self):
        document = json.loads(export_scenario("Training", SAMPLE))
        self.assertEqual(document["schema_version"], EXPORT_SCHEMA_VERSION)

    def test_invalid_scenario_cannot_be_exported(self):
        with self.assertRaises(ScenarioTransferError):
            export_scenario("Broken", {"nodes": ["A", "A"], "roads": []})

    def test_invalid_utf8_is_rejected(self):
        with self.assertRaisesRegex(ScenarioTransferError, "UTF-8"):
            import_scenario(b"\xff")

    def test_duplicate_json_keys_are_rejected(self):
        raw = b'{"schema_version":1,"name":"A","name":"B","scenario":{}}'
        with self.assertRaisesRegex(ScenarioTransferError, "duplicate"):
            import_scenario(raw)

    def test_unknown_export_fields_are_rejected(self):
        raw = json.dumps({
            "schema_version": 1,
            "name": "Training",
            "scenario": SAMPLE,
            "database_path": "/secret/path",
        }).encode()
        with self.assertRaisesRegex(ScenarioTransferError, "unsupported"):
            import_scenario(raw)

    def test_unsupported_schema_version_is_rejected(self):
        raw = json.dumps({
            "schema_version": 99,
            "name": "Training",
            "scenario": SAMPLE,
        }).encode()
        with self.assertRaisesRegex(ScenarioTransferError, "unsupported"):
            import_scenario(raw)

    def test_invalid_domain_scenario_is_rejected(self):
        raw = json.dumps({
            "schema_version": 1,
            "name": "Training",
            "scenario": {"nodes": ["A"], "roads": [{"id": "R", "source": "A", "target": "X", "travel_time_minutes": 1}]},
        }).encode()
        with self.assertRaises(ScenarioTransferError):
            import_scenario(raw)

    def test_export_name_length_is_bounded(self):
        with self.assertRaises(ScenarioTransferError):
            export_scenario("x" * 121, SAMPLE)


if __name__ == "__main__":
    unittest.main()
