"""External-signal-only rate limiter (cooldown never triggered by internal counters)."""

import time


class RateLimiter:
    def __init__(self) -> None:
        self._until = 0.0

    def signal_external_limit(self, seconds: float) -> None:
        self._until = max(self._until, time.time() + seconds)

    def active(self) -> bool:
        return time.time() < self._until

    def clear(self) -> None:
        self._until = 0.0


# Process-wide limiter driven only by external signals (e.g. provider 429 headers).
default_limiter = RateLimiter()