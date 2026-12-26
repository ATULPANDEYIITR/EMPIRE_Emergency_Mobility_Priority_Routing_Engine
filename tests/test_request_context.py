import unittest

from empire.request_context import resolve_request_id


class RequestIdTests(unittest.TestCase):
    def test_valid_client_identifier_is_preserved(self):
        self.assertEqual(resolve_request_id("req-123.test:abc"), "req-123.test:abc")

    def test_missing_identifier_generates_safe_random_value(self):
        first = resolve_request_id(None)
        second = resolve_request_id(None)
        self.assertEqual(len(first), 32)
        self.assertRegex(first, r"^[a-f0-9]{32}$")
        self.assertNotEqual(first, second)

    def test_empty_value_is_replaced(self):
        self.assertRegex(resolve_request_id(""), r"^[a-f0-9]{32}$")

    def test_oversized_identifier_is_replaced(self):
        self.assertRegex(resolve_request_id("x" * 65), r"^[a-f0-9]{32}$")

    def test_newline_and_log_injection_are_rejected(self):
        self.assertRegex(resolve_request_id("normal\nforged-log"), r"^[a-f0-9]{32}$")

    def test_non_ascii_identifier_is_rejected(self):
        self.assertRegex(resolve_request_id("référence"), r"^[a-f0-9]{32}$")


if __name__ == "__main__":
    unittest.main()
