"""Unit tests for the sliding-window rate limiter."""

from adapters.http.rate_limit import SlidingWindowRateLimiter


def test_allows_requests_under_the_limit() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60.0)

    assert limiter.allow("client") is True
    assert limiter.allow("client") is True
    assert limiter.allow("client") is True


def test_blocks_requests_over_the_limit() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=2, window_seconds=60.0)

    limiter.allow("client")
    limiter.allow("client")

    assert limiter.allow("client") is False


def test_separate_keys_have_separate_budgets() -> None:
    limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=60.0)

    assert limiter.allow("a") is True
    assert limiter.allow("b") is True
    assert limiter.allow("a") is False


def test_window_resets_after_it_elapses() -> None:
    # A zero-width window means every prior timestamp is already outside it, so the
    # bucket is cleared on the next check and requests are always permitted.
    limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=0.0)

    assert limiter.allow("client") is True
    assert limiter.allow("client") is True
