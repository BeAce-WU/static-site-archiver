"""Opt-in wall-clock profiling for the crawler/staging/exporter pipeline.

Disabled by default: every helper is a cheap no-op when no collector is active,
so normal task behavior and output stay unchanged.  Only in-memory counters
are touched while a benchmark is running; a JSON summary is written explicitly
by the caller (benchmark harness) via ``BenchCollector.save``.
"""
from __future__ import annotations

import asyncio
import functools
import json
import math
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


def now() -> float:
    return time.perf_counter()


class BenchCollector:
    def __init__(self, *, max_samples: int = 5000) -> None:
        self._lock = threading.RLock()
        self._records: dict[str, dict[str, Any]] = {}
        self._counters: dict[str, int] = {}
        self._meta: dict[str, Any] = {}
        self._max_samples = max_samples

    def record(
        self,
        name: str,
        seconds: float,
        *,
        count: int = 1,
        failed: int = 0,
        retries: int = 0,
        bytes: int = 0,
    ) -> None:
        elapsed = max(0.0, float(seconds))
        with self._lock:
            row = self._records.get(name)
            if row is None:
                row = {"count": 0, "total_seconds": 0.0, "samples": [], "failed": 0, "retries": 0, "bytes": 0}
                self._records[name] = row
            row["count"] += int(count)
            row["total_seconds"] += elapsed
            row["failed"] += int(failed)
            row["retries"] += int(retries)
            row["bytes"] += int(bytes)
            if len(row["samples"]) < self._max_samples:
                row["samples"].append(elapsed)

    def set_counter(self, name: str, value: int) -> None:
        with self._lock:
            self._counters[name] = int(value)

    def add_counter(self, name: str, value: int = 1) -> None:
        with self._lock:
            self._counters[name] = self._counters.get(name, 0) + int(value)

    def set_meta(self, key: str, value: Any) -> None:
        with self._lock:
            self._meta[key] = value

    @staticmethod
    def _percentile(sorted_samples: list[float], fraction: float) -> float:
        if not sorted_samples:
            return 0.0
        index = min(len(sorted_samples) - 1, max(0, math.ceil(fraction * len(sorted_samples)) - 1))
        return sorted_samples[index]

    def summary(self) -> dict[str, Any]:
        with self._lock:
            records: dict[str, Any] = {}
            for name, row in self._records.items():
                samples = sorted(row["samples"])
                count = row["count"]
                records[name] = {
                    "count": count,
                    "total_seconds": round(row["total_seconds"], 6),
                    "avg_ms": round((row["total_seconds"] / count) * 1000.0, 3) if count else 0.0,
                    "p95_ms": round(self._percentile(samples, 0.95) * 1000.0, 3),
                    "max_ms": round((samples[-1] if samples else 0.0) * 1000.0, 3),
                    "failed": row["failed"],
                    "retries": row["retries"],
                    "bytes": row["bytes"],
                    "samples_ms": [round(sample * 1000.0, 3) for sample in samples],
                }
            return {
                "generated_at": time.time(),
                "meta": dict(self._meta),
                "counters": dict(self._counters),
                "records": records,
            }

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self.summary(), ensure_ascii=False, indent=2)
        temporary = target.with_name(target.name + ".tmp")
        temporary.write_text(payload + "\n", encoding="utf-8", newline="\n")
        temporary.replace(target)
        return target


_active: BenchCollector | None = None
_active_lock = threading.Lock()


def active() -> bool:
    return _active is not None


def activate() -> BenchCollector:
    global _active
    with _active_lock:
        _active = BenchCollector()
        return _active


def deactivate() -> BenchCollector | None:
    global _active
    with _active_lock:
        collector = _active
        _active = None
        return collector


def record(name: str, seconds: float, **kwargs: Any) -> None:
    collector = _active
    if collector is not None:
        collector.record(name, seconds, **kwargs)


def set_counter(name: str, value: int) -> None:
    collector = _active
    if collector is not None:
        collector.set_counter(name, value)


def add_counter(name: str, value: int = 1) -> None:
    collector = _active
    if collector is not None:
        collector.add_counter(name, value)


def set_meta(key: str, value: Any) -> None:
    collector = _active
    if collector is not None:
        collector.set_meta(key, value)


@contextmanager
def timer(name: str, *, count: int = 1, failed: int = 0, retries: int = 0, bytes: int = 0) -> Iterator[None]:
    collector = _active
    if collector is None:
        yield
        return
    started = time.perf_counter()
    try:
        yield
    finally:
        collector.record(name, time.perf_counter() - started, count=count, failed=failed, retries=retries, bytes=bytes)


def timed(name: str, **attrs: Any):
    """Decorator measuring sync or async call duration; no-op without a collector."""
    def decorate(fn):
        if asyncio.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def async_wrapper(*args, **kwargs):
                collector = _active
                if collector is None:
                    return await fn(*args, **kwargs)
                started = time.perf_counter()
                try:
                    return await fn(*args, **kwargs)
                finally:
                    collector.record(name, time.perf_counter() - started, **attrs)
            return async_wrapper

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            collector = _active
            if collector is None:
                return fn(*args, **kwargs)
            started = time.perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                collector.record(name, time.perf_counter() - started, **attrs)
        return wrapper
    return decorate
