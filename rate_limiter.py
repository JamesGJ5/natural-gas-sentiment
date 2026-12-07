from collections import deque
from math import ceil
from threading import Lock
from time import monotonic


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int):
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._requests: deque[float] = deque()
        self._lock = Lock()

    def check(self) -> int | None:
        with self._lock:
            now = monotonic()
            cutoff = now - self._window_seconds

            while self._requests and self._requests[0] <= cutoff:
                self._requests.popleft()

            if len(self._requests) >= self._max_requests:
                return ceil(
                    self._requests[0] + self._window_seconds - now
                )

            self._requests.append(now)
            return None