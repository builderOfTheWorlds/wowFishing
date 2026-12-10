"""Ignore repeat triggers that arrive within a short window of an accepted one."""
import threading
import time


class Debounce:
    """allow() is True at most once per `interval_s`; thread-safe (hotkey callbacks can fire concurrently)."""

    def __init__(self, interval_s: float = 1.0, clock=time.monotonic):
        self.interval_s = interval_s
        self.clock = clock
        self._lock = threading.Lock()
        self._last: float | None = None

    def allow(self) -> bool:
        with self._lock:
            now = self.clock()
            if self._last is not None and now - self._last < self.interval_s:
                return False
            self._last = now
            return True
