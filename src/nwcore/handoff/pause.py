"""The pause the interactive mode asks of the person after a pausing record: the record it follows, the step it closes, and the
question. The question keeps the legacy wording, so the differential compares the text the person sees."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Pause:
    after_seq: int
    after_step: str
    question: str

    @classmethod
    def after(cls, seq: int, step: str, next_step: str | None) -> Pause:
        destination = (
            f"'{next_step}' can start"
            if next_step is not None
            else "the delivery can close"
        )
        return cls(seq, step, f"Accept the result of '{step}' so that {destination}?")
