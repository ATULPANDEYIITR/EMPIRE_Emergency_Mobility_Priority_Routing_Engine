import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DiagnosticsFrontendTests(unittest.TestCase):
    def test_dashboard_has_accessible_diagnostics_panel(self):
        html = (ROOT / "empire" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="analyze-scenario"', html)
        self.assertIn('id="diagnostics-panel"', html)
        self.assertIn('aria-live="polite"', html)

    def test_dashboard_calls_diagnostics_api(self):
        js = (ROOT / "empire" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("async function analyzeScenario()", js)
        self.assertIn("/diagnostics", js)
        self.assertIn("diagnostics-warnings", js)


if __name__ == "__main__":
    unittest.main()
