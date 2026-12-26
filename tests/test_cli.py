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

    def test_csv_output_uses_route_report_columns(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "main.py"),
                "--scenario",
                str(ROOT / "examples" / "lucknow_demo.json"),
                "--format",
                "csv",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("request_id,vehicle_type,status,priority_score"))
        self.assertIn("AMB-001", result.stdout)

    def test_csv_is_rejected_for_validation_only(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "main.py"),
                "--scenario",
                str(ROOT / "examples" / "lucknow_demo.json"),
                "--format",
                "csv",
                "--validate-only",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("only available for route planning", result.stderr)

    def test_validate_only_reports_counts_without_route_planning(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "main.py"),
                "--scenario",
                str(ROOT / "examples" / "lucknow_demo.json"),
                "--validate-only",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["valid"])
        self.assertGreater(payload["nodes"], 0)
        self.assertGreater(payload["roads"], 0)
        self.assertGreater(payload["requests"], 0)
        self.assertNotIn("plans", payload)

    def test_diagnostics_reports_graph_structure(self):
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "main.py"),
                "--scenario",
                str(ROOT / "examples" / "lucknow_demo.json"),
                "--diagnostics",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertIn("network", payload)
        self.assertIn("weakly_connected_components", payload["network"])
        self.assertFalse(payload["live_traffic_used"])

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
