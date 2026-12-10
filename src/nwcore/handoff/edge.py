"""The state of one dependency edge: fresh, stale, or unwitnessed when no witness was kept for it."""

from enum import Enum


class Edge(Enum):
    FRESH = "fresh"
    STALE = "stale"
    UNWITNESSED = "unwitnessed"
