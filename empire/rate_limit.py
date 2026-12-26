"""Small process-local sliding-window request limiter."""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable


class SlidingWindowRateLimiter:
    """Bounded per-client request limiter with an injectable monotonic clock.

    A limit of zero disables the limiter. Client keys should be derived from a
    trusted socket peer, not an untrusted forwarding header.
    """

    def __init__(
        self,
        limit: int,
        window_seconds: int,
        *,
        clock: Callable[[], float] = time.monotonic,
        max_clients: int = 4096,
    ) -> None:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 0:
            raise ValueError("limit must be a non-negative integer")
        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, int)
            or window_seconds < 1
        ):
            raise ValueError("window_seconds must be a positive integer")
        if isinstance(max_clients, bool) or not isinstance(max_clients, int) or max_clients < 1:
            raise ValueError("max_clients must be a positive integer")
        self.limit = limit
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self._clock = clock
        self._events: dict[str, deque[float]] = {}
        self._last_seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str) -> tuple[bool, int]:
        """Return whether the request is allowed and a retry delay in seconds."""
        if not isinstance(client_key, str) or not client_key:
            raise ValueError("client_key must be a non-empty string")
        if self.limit == 0:
            return True, 0

        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            events = self._events.get(client_key)
            if events is None:
                if len(self._events) >= self.max_clients:
                    oldest = min(self._last_seen, key=self._last_seen.__getitem__)
                    self._events.pop(oldest, None)
                    self._last_seen.pop(oldest, None)
                events = deque()
                self._events[client_key] = events

            while events and events[0] <= cutoff:
                events.popleft()
            self._last_seen[client_key] = now

            if len(events) >= self.limit:
                retry_after = max(1, math.ceil(self.window_seconds - (now - events[0])))
                return False, retry_after

            events.append(now)
            return True, 0
