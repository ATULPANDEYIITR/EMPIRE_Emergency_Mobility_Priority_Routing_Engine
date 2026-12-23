import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_sample_scenario_returns_json_plans(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "main.py"),
                "--scenario",
                str(ROOT / "examples" / "lucknow_demo.json"),
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["live_traffic_used"])
        self.assertFalse(payload["dispatch_executed"])
        self.assertEqual(payload["plans"][0]["request_id"], "AMB-001")
        self.assertEqual(payload["plans"][0]["status"], "planned")

    def test_invalid_json_returns_actionable_error(self):
        with tempfile.TemporaryDirectory() as directory:
            scenario = Path(directory) / "broken.json"
            scenario.write_text("{invalid", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "--scenario", str(scenario)],
                cwd=ROOT,
                text=True,
                capture_output=True,
                check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid JSON", result.stderr)


if __name__ == "__main__":
    unittest.main()
