"""The states of this slice. The later states of ADR-WORK-001 4.5 come with the slices that read their facts."""

from enum import Enum


class State(Enum):
    BACKLOG = "backlog"
    READY = "ready"
    DOING = "doing"
