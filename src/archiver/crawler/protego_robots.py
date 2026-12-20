"""``protego`` implementation of the crawler's robots parser boundary."""

from __future__ import annotations

from protego import Protego

from .robots import RobotsRules


class _ProtegoRules:
    """Bind a parsed protego object to the crawler's fixed User-Agent."""

    __slots__ = ("_parser", "_user_agent")

    def __init__(self, parser: Protego, user_agent: str) -> None:
        self._parser = parser
        self._user_agent = user_agent

    def allows(self, url: str) -> bool:
        return bool(self._parser.can_fetch(url, self._user_agent))

    def crawl_delay_seconds(self) -> float | None:
        return self._parser.crawl_delay(self._user_agent)


class ProtegoRobotsParser:
    """Parse robots.txt text with protego 0.7.x and bind it to one UA."""

    __slots__ = ()

    def parse(self, content: str, user_agent: str) -> RobotsRules:
        if not isinstance(content, str) or not isinstance(user_agent, str):
            raise TypeError("robots content and user_agent must be strings")
        if not user_agent.strip():
            raise ValueError("user_agent must not be empty")
        # Protego.parse is a classmethod that returns a new, populated parser;
        # it does not mutate the throwaway instance it is called on.
        parser = Protego.parse(content)
        return _ProtegoRules(parser, user_agent)
