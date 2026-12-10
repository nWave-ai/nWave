"""The closed set of refusal ids of nwexpress: the first word of every refusal's WHAT line (ADR-CORE-003 D2.2, law L-R1).

The root ids and InputUnreadable are the nwcore root vocabulary, the words nwdes prints; the law test checks them against
it. The other ids name the kind of decision a refusal makes. The id decides the exit code (nwcore.cli.exit_codes).
"""

from __future__ import annotations

from enum import StrEnum


class RefusalId(StrEnum):
    MISSING_FACT = "MissingFact"
    PART_INVALID = "PartInvalid"
    CONFIGURATION_MALFORMED = "ConfigurationMalformed"
    HANDOFF_INVALID = "HandoffInvalid"
    DANGLING_REFERENCE = "DanglingReference"
    ALREADY_EXISTS = "AlreadyExists"
    STEP_REFUSED = "StepRefused"
    CHECK_FAILED = "CheckFailed"
    POLICY_REFUSED = "PolicyRefused"
    USAGE_INVALID = "UsageInvalid"
    WRITE_FAILED = "WriteFailed"
    INPUT_UNREADABLE = "InputUnreadable"
    UNEXPECTED_FAILURE = "UnexpectedFailure"
