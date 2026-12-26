import unittest

from empire.rate_limit import SlidingWindowRateLimiter


class SlidingWindowRateLimiterTests(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.limiter = SlidingWindowRateLimiter(
            2, 10, clock=lambda: self.now, max_clients=2
        )

    def test_allows_requests_up_to_limit(self):
        self.assertEqual(self.limiter.allow("client-a"), (True, 0))
        self.assertEqual(self.limiter.allow("client-a"), (True, 0))

    def test_rejects_over_limit_with_retry_delay(self):
        self.limiter.allow("client-a")
        self.limiter.allow("client-a")
        self.assertEqual(self.limiter.allow("client-a"), (False, 10))

    def test_window_expires_old_requests(self):
        self.limiter.allow("client-a")
        self.limiter.allow("client-a")
        self.now += 10
        self.assertEqual(self.limiter.allow("client-a"), (True, 0))

    def test_clients_have_independent_windows(self):
        self.limiter.allow("client-a")
        self.limiter.allow("client-a")
        self.assertEqual(self.limiter.allow("client-b"), (True, 0))

    def test_disabled_limiter_always_allows(self):
        disabled = SlidingWindowRateLimiter(0, 60, clock=lambda: self.now)
        for _ in range(5):
            self.assertEqual(disabled.allow("client-a"), (True, 0))

    def test_client_registry_is_bounded(self):
        self.limiter.allow("client-a")
        self.limiter.allow("client-b")
        self.now += 1
        self.limiter.allow("client-c")
        self.assertLessEqual(len(self.limiter._events), 2)

    def test_client_key_must_be_non_empty(self):
        with self.assertRaises(ValueError):
            self.limiter.allow("")

    def test_invalid_settings_are_rejected(self):
        with self.assertRaises(ValueError):
            SlidingWindowRateLimiter(-1, 10)
        with self.assertRaises(ValueError):
            SlidingWindowRateLimiter(1, 0)
        with self.assertRaises(ValueError):
            SlidingWindowRateLimiter(1, 10, max_clients=0)

    def test_retry_delay_uses_remaining_window(self):
        self.limiter.allow("client-a")
        self.limiter.allow("client-a")
        self.now += 3.25
        self.assertEqual(self.limiter.allow("client-a"), (False, 7))


if __name__ == "__main__":
    unittest.main()
