import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AuditHistoryFrontendTests(unittest.TestCase):
    def test_dashboard_has_audit_history_controls(self):
        html = (ROOT / "empire" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="show-audit"', html)
        self.assertIn('id="audit-panel"', html)
        self.assertIn('id="audit-body"', html)
        self.assertIn('id="close-audit"', html)

    def test_audit_rows_are_rendered_as_text_nodes(self):
        js = (ROOT / "empire" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('api("/api/v1/audit?limit=50&offset=0")', js)
        self.assertIn("cell.textContent = String(value)", js)
        self.assertNotIn("audit-body').innerHTML", js)

    def test_audit_panel_has_accessible_live_region(self):
        html = (ROOT / "empire" / "static" / "index.html").read_text(encoding="utf-8")
        self.assertRegex(html, r'<section id="audit-panel"[^>]*aria-live="polite"')


if __name__ == "__main__":
    unittest.main()
