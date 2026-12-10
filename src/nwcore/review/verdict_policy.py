"""How many verdicts one candidate may receive: one, or the latest one wins. A tool passes its policy in as data."""

from __future__ import annotations

from enum import Enum


class VerdictPolicy(Enum):
    ONE = "one"
    LATEST_WINS = "latest-wins"
