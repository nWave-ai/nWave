"""The outcome a reviewer gives a candidate: accepted or rejected, the closed vocabulary of a verdict."""

from __future__ import annotations

from enum import Enum


class Outcome(Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
