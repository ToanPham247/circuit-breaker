# -*- coding: utf-8 -*-
"""circuit-breaker — stop hammering a failing dependency.

A circuit breaker wraps calls to something that can fail (an API, a node, a
downstream service). After ``failure_threshold`` consecutive failures it
**opens**: further calls fail fast with :class:`CircuitOpenError` instead of
waiting on a dead service. After ``recovery_timeout`` it goes **half-open** and
lets a single trial call through — success closes it again, another failure
re-opens it. This gives the dependency room to recover and keeps your own
threads from piling up on timeouts.

The clock is **injected**, so state transitions are fully deterministic in
tests — no real waiting.

    breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30)

    # call style
    result = breaker.call(requests.get, url)

    # or as a decorator
    @breaker
    def fetch(url): ...
"""
from __future__ import annotations

import time
from functools import wraps
from typing import Callable

__all__ = ["CircuitBreaker", "CircuitOpenError", "CLOSED", "OPEN", "HALF_OPEN"]

CLOSED, OPEN, HALF_OPEN = "closed", "open", "half_open"


class CircuitOpenError(Exception):
    """Raised when a call is rejected because the circuit is open."""


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 30.0,
                 *, clock: Callable[[], float] = time.monotonic,
                 expected_exception: type[BaseException] | tuple = Exception):
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1")
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self._clock = clock
        self._expected = expected_exception
        self._failures = 0
        self._opened_at: float | None = None
        self._state = CLOSED

    @property
    def state(self) -> str:
        """Current state, transitioning ``open`` → ``half_open`` once the
        recovery timeout has elapsed."""
        if self._state == OPEN and self._clock() - self._opened_at >= self.recovery_timeout:
            self._state = HALF_OPEN
        return self._state

    @property
    def failure_count(self) -> int:
        return self._failures

    def reset(self) -> None:
        """Force the breaker closed and clear the failure count."""
        self._failures = 0
        self._opened_at = None
        self._state = CLOSED

    def _on_success(self) -> None:
        self.reset()

    def _on_failure(self) -> None:
        self._failures += 1
        if self._state == HALF_OPEN or self._failures >= self.failure_threshold:
            self._state = OPEN
            self._opened_at = self._clock()

    def call(self, fn: Callable, *args, **kwargs):
        """Run ``fn(*args, **kwargs)`` through the breaker."""
        if self.state == OPEN:
            raise CircuitOpenError("circuit is open; call rejected")
        try:
            result = fn(*args, **kwargs)
        except self._expected:
            self._on_failure()
            raise
        self._on_success()
        return result

    def __call__(self, fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(*args, **kwargs):
            return self.call(fn, *args, **kwargs)
        return wrapper
