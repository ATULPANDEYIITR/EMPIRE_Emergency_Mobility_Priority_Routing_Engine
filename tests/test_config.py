import unittest
from pathlib import Path

from empire.config import (
    AppSettings,
    DEFAULT_ALLOWED_HOSTS,
    DEFAULT_MAX_API_BODY_BYTES,
    DEFAULT_RATE_LIMIT_REQUESTS,
    DEFAULT_RATE_LIMIT_WINDOW_SECONDS,
)


class AppSettingsTests(unittest.TestCase):
    def test_defaults_are_loopback_only(self):
        settings = AppSettings.from_env({})
        self.assertEqual(settings.database_path, Path("./data/empire.sqlite3"))
        self.assertEqual(settings.allowed_hosts, DEFAULT_ALLOWED_HOSTS)
        self.assertIsNone(settings.api_token)
        self.assertEqual(settings.max_api_body_bytes, DEFAULT_MAX_API_BODY_BYTES)
        self.assertEqual(settings.rate_limit_requests, DEFAULT_RATE_LIMIT_REQUESTS)
        self.assertEqual(settings.rate_limit_window_seconds, DEFAULT_RATE_LIMIT_WINDOW_SECONDS)

    def test_explicit_environment_values_are_parsed(self):
        token = "t" * 48
        settings = AppSettings.from_env({
            "EMPIRE_DB_PATH": "/tmp/empire.sqlite3",
            "EMPIRE_API_TOKEN": token,
            "EMPIRE_ALLOWED_HOSTS": "EMP.example,localhost,emp.example",
            "EMPIRE_RATE_LIMIT_REQUESTS": "20",
            "EMPIRE_RATE_LIMIT_WINDOW_SECONDS": "30",
        })
        self.assertEqual(settings.database_path, Path("/tmp/empire.sqlite3"))
        self.assertEqual(settings.api_token, token)
        self.assertEqual(settings.allowed_hosts, ("emp.example", "localhost"))
        self.assertEqual(settings.rate_limit_requests, 20)
        self.assertEqual(settings.rate_limit_window_seconds, 30)

    def test_empty_token_is_treated_as_unconfigured(self):
        settings = AppSettings.from_env({"EMPIRE_API_TOKEN": ""})
        self.assertIsNone(settings.api_token)

    def test_weak_token_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "32 characters"):
            AppSettings.from_env({"EMPIRE_API_TOKEN": "weak"})

    def test_blank_database_path_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "EMPIRE_DB_PATH"):
            AppSettings.from_env({"EMPIRE_DB_PATH": "   "})

    def test_whitespace_inside_host_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "whitespace"):
            AppSettings.from_env({"EMPIRE_ALLOWED_HOSTS": "valid.example,invalid host"})

    def test_duplicate_hosts_are_removed(self):
        settings = AppSettings.from_env({"EMPIRE_ALLOWED_HOSTS": "localhost,localhost"})
        self.assertEqual(settings.allowed_hosts, ("localhost",))

    def test_small_body_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "1024"):
            AppSettings(
                database_path=Path("./data/test.sqlite3"),
                api_token=None,
                allowed_hosts=("localhost",),
                max_api_body_bytes=12,
            )

    def test_secret_is_not_in_repr(self):
        token = "s" * 48
        settings = AppSettings.from_env({"EMPIRE_API_TOKEN": token})
        self.assertNotIn(token, repr(settings))

    def test_invalid_rate_limit_values_are_rejected(self):
        with self.assertRaises(ValueError):
            AppSettings.from_env({"EMPIRE_RATE_LIMIT_REQUESTS": "-1"})
        with self.assertRaises(ValueError):
            AppSettings.from_env({"EMPIRE_RATE_LIMIT_WINDOW_SECONDS": "0"})


if __name__ == "__main__":
    unittest.main()
