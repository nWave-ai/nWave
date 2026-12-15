"""A finding derived from one no answer: the question it answers, the owner of that question, and the text its owner reads.

Nothing is stored for it: the findings of a review are read from its answers each time, so an answer and its finding cannot
disagree. The fields are the WHAT, the WHY and the HOW an owner needs: the obligation is the question text, the observation
is the expected and observed pair, the remediation is the reviewer's advice, and the locator is where the reviewer looked.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AnswerFinding:
    question: str
    owner: str
    locator: str
    obligation: str
    observation: str
    remediation: str
