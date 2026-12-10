"""The closed vocabulary of a review finding's measured fields, one definition both tools bind (ADR-CORE-004 D6).

NOT_RECORDED is the label a count prints for a finding whose stored record holds no value: a record written before the
field existed. Any other value outside these vocabularies is unknown and is counted loudly, never read as a value.
"""

from __future__ import annotations


MECHANICAL = ("seen", "not-seen", "not-checked")
STAGES = ("review", "gate", "person")
ESCAPE_STAGES = ("gate", "person")
FAILED_ON_CANDIDATE = "failed-on-candidate"
REPRODUCTIONS = (FAILED_ON_CANDIDATE,)
NOT_RECORDED = "not-recorded"
