"""The clock of one command: read once, before any decision, and passed to the pure core as text or seconds."""

import time
from datetime import UTC, datetime


def now_seconds() -> float:
    return time.time()


def utc_stamp(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
