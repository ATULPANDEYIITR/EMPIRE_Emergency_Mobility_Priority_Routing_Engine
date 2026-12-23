import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError


ROOT = Path(__file__).resolve().parents[1]


class ScenarioSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads((ROOT / "schemas" / "scenario.schema.json").read_text(encoding="utf-8"))
        cls.validator = Draft202012Validator(cls.schema)
        cls.sample = json.loads(
            (ROOT / "examples" / "lucknow_demo.json").read_text(encoding="utf-8")
        )

    def test_schema_is_valid_and_accepts_sample_scenario(self):
        Draft202012Validator.check_schema(self.schema)
        self.validator.validate(self.sample)

    def test_schema_rejects_invalid_road_cost(self):
        scenario = copy.deepcopy(self.sample)
        scenario["roads"][0]["travel_time_minutes"] = 0
        with self.assertRaises(ValidationError):
            self.validator.validate(scenario)

    def test_schema_rejects_unknown_fields(self):
        scenario = copy.deepcopy(self.sample)
        scenario["unexpected"] = True
        with self.assertRaises(ValidationError):
            self.validator.validate(scenario)

    def test_schema_rejects_invalid_priority_level(self):
        scenario = copy.deepcopy(self.sample)
        scenario["requests"][0]["emergency_level"] = 6
        with self.assertRaises(ValidationError):
            self.validator.validate(scenario)


if __name__ == "__main__":
    unittest.main()
