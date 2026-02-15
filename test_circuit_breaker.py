# -*- coding: utf-8 -*-
import pytest

from circuit_breaker import CircuitBreaker, CircuitOpenError, CLOSED, OPEN, HALF_OPEN


class FakeClock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, dt): self.t += dt


def boom():
    raise ValueError("nope")


def test_stays_closed_on_success():
    cb = CircuitBreaker(failure_threshold=3)
    assert cb.call(lambda: 42) == 42
    assert cb.state == CLOSED


def test_opens_after_threshold_failures():
    cb = CircuitBreaker(failure_threshold=3, clock=FakeClock())
    for _ in range(3):
        with pytest.raises(ValueError):
            cb.call(boom)
    assert cb.state == OPEN


def test_open_rejects_without_calling():
    clk = FakeClock()
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=30, clock=clk)
    with pytest.raises(ValueError):
        cb.call(boom)
    assert cb.state == OPEN

    called = []
    with pytest.raises(CircuitOpenError):
        cb.call(lambda: called.append(1))
    assert called == []          # underlying fn never ran


def test_half_open_after_timeout_then_close_on_success():
    clk = FakeClock()
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=30, clock=clk)
    with pytest.raises(ValueError):
        cb.call(boom)
    clk.advance(30)
    assert cb.state == HALF_OPEN
    assert cb.call(lambda: "ok") == "ok"     # trial succeeds
    assert cb.state == CLOSED


def test_half_open_failure_reopens():
    clk = FakeClock()
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=30, clock=clk)
    with pytest.raises(ValueError):
        cb.call(boom)
    clk.advance(30)
    assert cb.state == HALF_OPEN
    with pytest.raises(ValueError):
        cb.call(boom)                         # trial fails -> re-open
    assert cb.state == OPEN


def test_success_resets_failure_count():
    cb = CircuitBreaker(failure_threshold=3, clock=FakeClock())
    for _ in range(2):
        with pytest.raises(ValueError):
            cb.call(boom)
    cb.call(lambda: 1)                         # success resets streak
    assert cb.failure_count == 0
    assert cb.state == CLOSED


def test_decorator_form():
    clk = FakeClock()
    cb = CircuitBreaker(failure_threshold=1, recovery_timeout=5, clock=clk)

    @cb
    def flaky(x):
        if x < 0:
            raise ValueError("neg")
        return x * 2

    assert flaky(3) == 6
    with pytest.raises(ValueError):
        flaky(-1)
    with pytest.raises(CircuitOpenError):
        flaky(3)


def test_bad_threshold():
    with pytest.raises(ValueError):
        CircuitBreaker(failure_threshold=0)
