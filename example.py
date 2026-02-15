# -*- coding: utf-8 -*-
"""Trip a breaker on repeated failures, then watch it recover — with a fake
clock so it runs instantly."""
from circuit_breaker import CircuitBreaker, CircuitOpenError


class FakeClock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def advance(self, dt): self.t += dt


clk = FakeClock()
breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=20, clock=clk)

calls = {"n": 0}


def flaky_service():
    calls["n"] += 1
    if clk.t < 20:                 # "down" for the first 20 seconds
        raise ConnectionError("service unavailable")
    return "ok"


for i in range(6):
    try:
        print(f"t={clk.t:>4.0f}  call -> {breaker.call(flaky_service)}  [{breaker.state}]")
    except CircuitOpenError:
        print(f"t={clk.t:>4.0f}  rejected fast (circuit {breaker.state}) — service not touched")
    except ConnectionError as e:
        print(f"t={clk.t:>4.0f}  failed: {e}  [{breaker.state}]")
    clk.advance(8)

print("\nactual calls made to the service:", calls["n"], "(breaker shielded the rest)")
