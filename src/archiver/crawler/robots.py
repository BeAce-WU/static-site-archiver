"""Robots.txt parser interface and the resulting allow/deny policy.

The pure-Python ``protego`` parser will be wrapped behind ``RobotsParser`` in
the dependency stage.  Tests in this stage inject small deterministic rules.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class RobotsRules(Protocol):
    """User-agent-bound rules returned by a parser implementation."""

    def allows(self, url: str) -> bool: ...

    def crawl_delay_seconds(self) -> float | None: ...


class RobotsParser(Protocol):
    """Parser boundary implemented later by the approved ``protego`` adapter."""

    def parse(self, content: str, user_agent: str) -> RobotsRules: ...


class RobotsMode(str, Enum):
    ALLOW_ALL = "allow_all"
    RULES = "rules"
    DISALLOW_ALL = "disallow_all"


@dataclass(frozen=True, slots=True)
class RobotsPolicy:
    """The engine's only view of robots.txt after fetching has finished."""

    mode: RobotsMode
    rules: RobotsRules | None = None

    def __post_init__(self) -> None:
        if self.mode is RobotsMode.RULES and self.rules is None:
            raise ValueError("rules mode requires a rules object")
        if self.mode is not RobotsMode.RULES and self.rules is not None:
            raise ValueError("allow-all/disallow-all policies cannot carry rules")

    @classmethod
    def allow_all(cls) -> RobotsPolicy:
        return cls(RobotsMode.ALLOW_ALL)

    @classmethod
    def disallow_all(cls) -> RobotsPolicy:
        return cls(RobotsMode.DISALLOW_ALL)

    @classmethod
    def from_rules(cls, rules: RobotsRules) -> RobotsPolicy:
        return cls(RobotsMode.RULES, rules)

    def allows(self, url: str) -> bool:
        if self.mode is RobotsMode.ALLOW_ALL:
            return True
        if self.mode is RobotsMode.DISALLOW_ALL:
            return False
        if self.rules is None:  # defensive; __post_init__ rejects this state
            return False
        return bool(self.rules.allows(url))

    def crawl_delay_seconds(self) -> float | None:
        if self.rules is None:
            return None
        value = self.rules.crawl_delay_seconds()
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        delay = float(value)
        if not math.isfinite(delay) or delay <= 0:
            return None
        return max(delay, 1.5)
