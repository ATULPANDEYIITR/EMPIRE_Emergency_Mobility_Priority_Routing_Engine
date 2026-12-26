import unittest

from empire.errors import APIError, FieldIssue, code_for_status, error_payload


class APIErrorTests(unittest.TestCase):
    def test_error_payload_has_stable_keys(self):
        payload = error_payload(
            code="validation_failed",
            message="The scenario is invalid.",
            request_id="req-123",
            issues=[FieldIssue("roads[0].id", "required", "Road id is required.")],
        )
        self.assertEqual(set(payload), {"error"})
        self.assertEqual(
            payload["error"],
            {
                "code": "validation_failed",
                "message": "The scenario is invalid.",
                "request_id": "req-123",
                "issues": [
                    {
                        "field": "roads[0].id",
                        "code": "required",
                        "message": "Road id is required.",
                    }
                ],
            },
        )

    def test_error_payload_omits_empty_issues(self):
        payload = error_payload(
            code="not_found",
            message="Scenario not found.",
            request_id="req-456",
        )
        self.assertNotIn("issues", payload["error"])

    def test_status_codes_have_stable_public_codes(self):
        self.assertEqual(code_for_status(404), "not_found")
        self.assertEqual(code_for_status(413), "payload_too_large")
        self.assertEqual(code_for_status(599), "request_failed")

    def test_api_error_rejects_non_error_status(self):
        with self.assertRaises(ValueError):
            APIError(200, "ok", "Not an error")

    def test_api_error_rejects_empty_message(self):
        with self.assertRaises(ValueError):
            APIError(400, "bad_request", "   ")


if __name__ == "__main__":
    unittest.main()
