"""The decision on the class of a finding that a new candidate needs once the review rounds reach their limit.

After the limit a further patch of the same finding is the wrong move: the finding returns to its owner with a decision on
its CLASS, the property that makes the next instance impossible, or with the decision to split the goal. A blank or
one-word text is no decision, hence a minimum length. The rule is pure and has one owner, here: every tool that reviews
asks it the same two questions, whether a decision is asked and whether a text is one.
"""

from __future__ import annotations


MIN_CHARS = 30


class ClassDecision:
    @staticmethod
    def problems(text: str | None) -> list[str]:
        """What is wrong with a decision text; empty when it is a decision."""
        if text is None:
            return ["--class-decision is missing"]
        length = len(text.strip())
        if length < MIN_CHARS:
            return [
                f"--class-decision needs at least {MIN_CHARS} characters, got {length}"
            ]
        return []

    @staticmethod
    def asked(rounds: int, limit: int, required: bool, new: bool) -> bool:
        """A decision is asked for a new candidate, once the rounds reach the limit, when the rule is required."""
        return required and new and rounds >= limit
