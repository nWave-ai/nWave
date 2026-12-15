"""The closed basis of a rejected review: the reasons a rejection may name, and the check of a basis value.

A rejection is a claim against the candidate. It holds only when one of these reasons names what the reviewer saw.
A defect the base already has is not a reason by itself: it blocks only when it breaks a sentence of the acceptance
(`acceptance-sentence`) or makes the required verification untrustworthy (`verification-invalid`). Otherwise the
reviewer records the verdict accepted and keeps the defect as a note for its owner.
"""

from __future__ import annotations

from dataclasses import dataclass


REASONS: dict[str, str] = {
    "regression": "a case the base passes and the candidate fails, shown against the base",
    "acceptance-sentence": "a case that breaks a sentence of the request's acceptance, whether or not the base has it",
    "new-loss": "the candidate loses or corrupts data the base kept",
    "verification-invalid": "a defect, also one the base has, that makes the required verification untrustworthy",
}


@dataclass(frozen=True)
class ReviewBasis:
    """The reasons of one rejected review, each from the closed vocabulary, in the order given and without repeats."""

    reasons: tuple[str, ...]

    @property
    def text(self) -> str:
        return ",".join(self.reasons)

    @staticmethod
    def vocabulary() -> str:
        return ", ".join(REASONS)

    @staticmethod
    def problems(text: str) -> list[str]:
        """What is wrong with a basis value: an empty value, a word outside the vocabulary or a repeated word."""
        words = [word.strip() for word in text.split(",")]
        problems: list[str] = []
        if not text.strip():
            return [f"--basis is empty: use one or more of {ReviewBasis.vocabulary()}"]
        for word in words:
            if word not in REASONS:
                problems.append(
                    f"--basis '{word}' is not a reason: use {ReviewBasis.vocabulary()}"
                )
        if len(set(words)) != len(words):
            problems.append("--basis repeats a reason")
        return problems

    @staticmethod
    def parse(text: str) -> ReviewBasis:
        """The basis of a value that has no problems."""
        return ReviewBasis(tuple(word.strip() for word in text.split(",")))
