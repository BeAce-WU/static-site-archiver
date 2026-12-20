"""Static crawler core built on the Python standard library.

Network and robots-parser dependencies are injected.  See
``archiver.crawler.transport`` and ``archiver.crawler.robots`` for the two
boundaries that optional third-party adapters implement in the dependency
stage.
"""

from .config import CrawlConfig
from .engine import CrawlEngine
from .models import (
    CancelToken,
    CrawlEvent,
    CrawlResult,
    CrawlStats,
    EventKind,
    FailureItem,
    FailureReason,
    RawPage,
    SkipReason,
    SkippedItem,
    StopReason,
)
from .robots import RobotsMode, RobotsParser, RobotsPolicy, RobotsRules
from .transport import (
    HttpTransport,
    HttpResponse,
    TransportError,
    TransportTimeout,
)

__all__ = [
    "CancelToken",
    "CrawlConfig",
    "CrawlEngine",
    "CrawlEvent",
    "CrawlResult",
    "CrawlStats",
    "EventKind",
    "FailureItem",
    "FailureReason",
    "HttpResponse",
    "HttpTransport",
    "RawPage",
    "RobotsMode",
    "RobotsParser",
    "RobotsPolicy",
    "RobotsRules",
    "SkipReason",
    "SkippedItem",
    "StopReason",
    "TransportError",
    "TransportTimeout",
]
