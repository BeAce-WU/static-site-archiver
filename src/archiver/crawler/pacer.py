"""Single-flight request pacing with a hard minimum interval."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable
from email.utils import parsedate_to_datetime


MIN_REQUEST_INTERVAL_SECONDS = 1.5
MAX_REQUEST_INTERVAL_SECONDS = 3600.0


def validate_interval(
    seconds: float,
    *,
    maximum: float = MAX_REQUEST_INTERVAL_SECONDS,
    minimum: float = MIN_REQUEST_INTERVAL_SECONDS,
) -> float:
    """Validate a configured request interval or robots crawl-delay."""

    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        raise ValueError("request interval must be a finite number")
    value = float(seconds)
    if not math.isfinite(value):
        raise ValueError("request interval must be finite")
    if value < minimum:
        raise ValueError(
            f"request interval must be at least {minimum:.1f} seconds"
        )
    if value > maximum:
        raise ValueError(f"request interval must not exceed {maximum:g} seconds")
    return value


class RequestPacer:
    """Serialise requests and cool down after every attempt.

    ``acquire()`` waits until the cooldown that followed the previous request
    has elapsed.  ``release()`` records the end of an attempt, whether it
    succeeded or failed.  The first request is not delayed.
    """

    __slots__ = ("_interval", "_clock", "_sleep", "_last_finished", "_minimum")

    def __init__(
        self,
        interval_seconds: float,
        *,
        minimum_interval: float = MIN_REQUEST_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._minimum = minimum_interval
        self._interval = validate_interval(interval_seconds, minimum=minimum_interval)
        self._clock = clock
        self._sleep = sleep
        self._last_finished: float | None = None

    @property
    def interval_seconds(self) -> float:
        return self._interval

    def raise_interval(self, interval_seconds: float) -> None:
        """Raise the interval, for example when robots declares Crawl-delay.

        The configured interval is never lowered.  Finite positive
        ``Crawl-delay`` values below the hard minimum are harmless because
        they cannot reduce the existing interval.  Values above the
        user-facing upper bound are honoured rather than capped.
        """

        if isinstance(interval_seconds, bool) or not isinstance(interval_seconds, (int, float)):
            raise ValueError("crawl delay must be a finite number")
        value = float(interval_seconds)
        if not math.isfinite(value) or value <= 0:
            raise ValueError("crawl delay must be finite and positive")
        self._interval = max(self._interval, value, self._minimum)

    def delay_next(self, seconds: float) -> None:
        """Force at least ``seconds`` from now before the next request may start."""

        if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
            return
        value = float(seconds)
        if not math.isfinite(value) or value <= 0:
            return
        last = self._clock()
        self._last_finished = last - self._interval + value

    async def wait(self) -> None:
        """Wait for the current cooldown without sleeping before the first request."""

        if self._last_finished is None:
            return
        elapsed = self._clock() - self._last_finished
        remaining = self._interval - elapsed
        if remaining > 0:
            await self._sleep(remaining)

    def wait_remaining(self) -> float:
        """Seconds until the next request may start (0 before the first or after cooldown)."""

        if self._last_finished is None:
            return 0.0
        remaining = self._interval - (self._clock() - self._last_finished)
        return max(0.0, remaining)

    async def acquire(self) -> None:
        await self.wait()

    def release(self) -> None:
        """Record the end of the most recent request attempt."""

        self._last_finished = self._clock()

    async def __aenter__(self) -> RequestPacer:
        await self.acquire()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.release()


def parse_retry_after(value: str | None, *, now: float | None = None) -> float | None:
    """Parse a Retry-After header (delta seconds or HTTP-date) into seconds."""

    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        number = float(text)
    except ValueError:
        number = None
    if number is not None:
        if math.isfinite(number) and number >= 0:
            return min(number, 3600.0)
        return None
    try:
        target = parsedate_to_datetime(text)
    except (TypeError, ValueError, OverflowError):
        return None
    if target is None:
        return None
    if target.tzinfo is None:
        from datetime import timezone

        target = target.replace(tzinfo=timezone.utc)
    current = time.time() if now is None else now
    return max(0.0, min(target.timestamp() - current, 3600.0))


def backoff_delay(attempt: int, retry_after: float | None = None) -> float:
    """Conservative exponential backoff, honouring a server Retry-After when present."""

    base = min(60.0, 2.0 * (2 ** max(0, attempt)))
    if retry_after is not None:
        return max(base, min(float(retry_after), 3600.0))
    return base


class HostRateLimiter:
    """Same-origin aggregate rate limiter with bounded concurrency.

    At most ``concurrency`` requests may be in flight and request starts are
    spaced by ``interval / concurrency``; the aggregate rate for one host is
    therefore capped at ``concurrency`` requests per interval. A global
    cooldown (for 429/503) delays every worker on that host.
    """

    def __init__(
        self,
        interval_seconds: float,
        *,
        concurrency: int = 1,
        max_concurrency: int = 16,
        minimum_interval: float = MIN_REQUEST_INTERVAL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._minimum = minimum_interval
        self._interval = validate_interval(interval_seconds, minimum=minimum_interval)
        if isinstance(concurrency, bool) or not isinstance(concurrency, int) or not 1 <= concurrency <= max_concurrency:
            raise ValueError(f"concurrency must be an integer from 1 to {max_concurrency}")
        self._concurrency = concurrency
        self._clock = clock
        self._sleep = sleep
        self._semaphore = asyncio.Semaphore(concurrency)
        self._lock = asyncio.Lock()
        self._next_start = 0.0
        self._cooldown_until = 0.0

    @property
    def interval_seconds(self) -> float:
        return self._interval

    @property
    def concurrency(self) -> int:
        return self._concurrency

    def _spacing(self) -> float:
        return self._interval / self._concurrency

    async def acquire(self) -> None:
        await self._semaphore.acquire()
        try:
            async with self._lock:
                now = self._clock()
                start = max(now, self._next_start, self._cooldown_until)
                self._next_start = start + self._spacing()
                wait = start - now
            if wait > 0:
                await self._sleep(wait)
        except BaseException:
            self._semaphore.release()
            raise

    def release(self) -> None:
        self._semaphore.release()

    async def raise_interval(self, interval_seconds: float) -> None:
        if not math.isfinite(float(interval_seconds)) or float(interval_seconds) <= 0:
            return
        async with self._lock:
            self._interval = max(self._interval, float(interval_seconds), self._minimum)

    async def penalize(self, seconds: float) -> None:
        if not math.isfinite(float(seconds)) or float(seconds) <= 0:
            return
        async with self._lock:
            self._cooldown_until = max(self._cooldown_until, self._clock() + float(seconds))

    async def __aenter__(self) -> "HostRateLimiter":
        await self.acquire()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.release()
