"""Why a generic kind refused a value: one member per refusal the kinds can give."""

from __future__ import annotations

from enum import Enum


class RefusalReason(Enum):
    TOO_SHORT = "too_short"
    NOT_IN_CHOICES = "not_in_choices"
    NOT_AN_INTEGER = "not_an_integer"
    NOT_A_BOOLEAN = "not_a_boolean"
    SHELL_OPERATOR = "shell_operator"
    INVALID_COMMAND_LINE = "invalid_command_line"
    EMPTY_COMMAND = "empty_command"
    NO_PREFIX_ID = "no_prefix_id"
    MISSING_IDS = "missing_ids"
    SHORT_EVIDENCE = "short_evidence"
