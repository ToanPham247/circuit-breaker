# circuit-breaker

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)


Stop hammering a failing dependency. A circuit breaker wraps calls to something
that can fail (an API, an RPC node, a downstream service): after
`failure_threshold` consecutive failures it **opens** and further calls fail
fast with `CircuitOpenError` instead of piling up on timeouts. After
`recovery_timeout` it goes **half-open** and lets a single trial through —
success closes it, another failure re-opens it.

The clock is **injected**, so the state machine is fully deterministic in tests
— no real waiting.

## Usage

```python
from circuit_breaker import CircuitBreaker

breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30)

# call style
data = breaker.call(requests.get, url)

# decorator style
@breaker
def fetch(url):
    return requests.get(url)
```

When open, calls short-circuit immediately:

```python
try:
    fetch(url)
except CircuitOpenError:
    use_cached_value()   # don't even touch the dead service
```

## States

```
CLOSED  --(failures >= threshold)-->  OPEN
OPEN    --(after recovery_timeout)-->  HALF_OPEN
HALF_OPEN --(trial succeeds)--> CLOSED
HALF_OPEN --(trial fails)-->    OPEN
```

## API

| Member | Description |
|--------|-------------|
| `CircuitBreaker(failure_threshold=5, recovery_timeout=30, *, clock=time.monotonic, expected_exception=Exception)` | |
| `.call(fn, *args, **kwargs)` | run through the breaker |
| `@breaker` | decorator form |
| `.state` | `"closed"` / `"open"` / `"half_open"` |
| `.failure_count` | consecutive failures |
| `.reset()` | force closed |
| `CircuitOpenError` | raised when open |

Pass `expected_exception` to only trip on certain errors (e.g. `ConnectionError`).

## Tests

```bash
pip install pytest
pytest -q
```

## License

MIT