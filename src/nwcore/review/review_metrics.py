"""The measurement of a review: rounds, findings, their declared fields and escapes, derived from the entries alone.

Pure over its arguments. The verdict entries decide the rounds; the measured findings decide the counts. Declared fields
(mechanical, stage) are labelled declared in the line, so a reader never takes them for measured facts. An escape is a
finding whose stage is gate or person: a defect a later gate or a person found after the review.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.review.review_measure import (
    ESCAPE_STAGES,
    FAILED_ON_CANDIDATE,
    MECHANICAL,
    NOT_RECORDED,
    STAGES,
)


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from nwcore.review.measured_finding import MeasuredFinding
    from nwcore.review.review_entry import ReviewEntry


@dataclass(frozen=True)
class ReviewMetrics:
    rounds: int
    findings: int
    reproduced: int
    mechanical: Mapping[str, int]
    stage: Mapping[str, int]
    escapes: int
    unknown: int

    @classmethod
    def of(
        cls,
        verdicts: Iterable[ReviewEntry],
        findings: Iterable[MeasuredFinding],
    ) -> ReviewMetrics:
        rows = tuple(findings)
        rounds = len(
            {entry.candidate for entry in verdicts if entry.outcome == "rejected"}
        )
        mechanical, unknown_mechanical = _tally(
            (row.mechanical for row in rows), MECHANICAL
        )
        stage, unknown_stage = _tally((row.stage for row in rows), STAGES)
        unknown_reproduction = sum(
            1 for row in rows if row.reproduction not in ("", FAILED_ON_CANDIDATE)
        )
        return cls(
            rounds=rounds,
            findings=len(rows),
            reproduced=sum(
                1 for row in rows if row.reproduction == FAILED_ON_CANDIDATE
            ),
            mechanical=mechanical,
            stage=stage,
            escapes=sum(1 for row in rows if row.stage in ESCAPE_STAGES),
            unknown=unknown_mechanical + unknown_stage + unknown_reproduction,
        )

    def line(self) -> str:
        return (
            f"findings {self.findings}; "
            f"mechanical {_describe(self.mechanical)} (declared); "
            f"stage {_describe(self.stage)} (declared); "
            f"escapes {self.escapes} (declared); "
            f"unknown values {self.unknown}."
        )


def _tally(
    values: Iterable[str], allowed: tuple[str, ...]
) -> tuple[dict[str, int], int]:
    counts = dict.fromkeys((*allowed, NOT_RECORDED), 0)
    unknown = 0
    for value in values:
        if value == "":
            counts[NOT_RECORDED] += 1
        elif value in allowed:
            counts[value] += 1
        else:
            unknown += 1
    return counts, unknown


def _describe(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{name} {count}" for name, count in counts.items())
