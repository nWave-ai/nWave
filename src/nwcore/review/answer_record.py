"""One review answer as the review log keeps it: the answer to one question of the printed list, for one candidate.

The value is plain; the rules that accept it are nwcore's (check_answer), and the verdict is nwcore's (derive_verdict).
Only the text the answer carries is stored; a field the answer does not carry is an empty string.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Answer:
    seq: int
    recorded_at: str
    subject: str
    question: str
    answer: str
    locator: str = ""
    expected: str = ""
    observed: str = ""
    red: str = ""
    reason: str = ""
    remediation: str = ""
    stage: str = ""
    mechanical: str = ""
    answer_kind: str = ""
    journal_records: int = 0
