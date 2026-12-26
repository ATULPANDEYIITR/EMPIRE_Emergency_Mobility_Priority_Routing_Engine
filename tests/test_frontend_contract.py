import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class FrontendContractTests(unittest.TestCase):
    def test_editor_tracks_and_submits_scenario_revision(self):
        source = (ROOT / "empire" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("revision: null", source)
        self.assertIn("expected_revision: state.revision", source)
        self.assertIn("state.revision = record.revision", source)

    def test_editor_understands_structured_api_errors(self):
        source = (ROOT / "empire" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("payload.error?.message", source)
        self.assertIn("error.status = response.status", source)

    def test_route_report_export_control_is_present(self):
        html = (ROOT / "empire" / "static" / "index.html").read_text(encoding="utf-8")
        source = (ROOT / "empire" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="export-csv"', html)
        self.assertIn("async function exportCsv()", source)


if __name__ == "__main__":
    unittest.main()
