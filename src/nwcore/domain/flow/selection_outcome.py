"""The reasons recipe selection names no recipe: the role has no declared recipe, or none of its recipes declares the task."""

from __future__ import annotations

from enum import Enum


class SelectionOutcome(Enum):
    UNKNOWN_ROLE = "unknown-role"
    NO_TASK = "no-task"
