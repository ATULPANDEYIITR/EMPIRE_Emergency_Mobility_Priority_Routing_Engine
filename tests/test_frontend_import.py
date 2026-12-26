import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ScenarioImportFrontendTests(unittest.TestCase):
    def test_dashboard_exposes_json_file_picker(self):
        html = (ROOT / "empire" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="import-scenario"', html)
        self.assertIn('id="scenario-import-file"', html)
        self.assertIn('accept=".json,application/json"', html)

    def test_import_enforces_browser_size_limit_and_uses_api(self):
        js = (ROOT / "empire" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("async function importScenarioFile(file)", js)
        self.assertIn("file.size > maxBytes", js)
        self.assertIn('api("/api/v1/scenarios/import"', js)
        self.assertIn('byId("scenario-import-file").value = ""', js)


if __name__ == "__main__":
    unittest.main()
