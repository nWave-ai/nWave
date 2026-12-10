"""The kinds of verdict a command judge gives: accepted, superseded, or the one refusal a run and its report earned."""

from __future__ import annotations

from enum import StrEnum


class CommandVerdictKind(StrEnum):
    ACCEPTED = "accepted"
    SUPERSEDED = "superseded"
    TIMED_OUT = "timed_out"
    NOT_FINISHED = "not_finished"
    EXIT_NOT_PASS = "exit_not_pass"
    PASSED_NOT_FAIL = "passed_not_fail"
    NO_REPORT = "no_report"
    UNREADABLE_REPORT = "unreadable_report"
    NO_TESTS = "no_tests"
