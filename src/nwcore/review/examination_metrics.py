"""The rework measure of one examination: its verdict counts, notes and floor findings, derived from its published record.

Pure over its arguments. A must row and a should row are counted apart. A not-examined verdict is counted by its reason,
unobservable or unstable, or other. A waiver is counted by the author who wrote it. The iteration is the examination's
place among its closes: first, then repair N. Notes are counted, not classed: a published note holds no kind, so the
line says so. Re-walked, kept, broke-a-passed-row and escalated come from the re-walk reader, never from this type.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from nwcore.review.examination_rewalk import ExaminationRewalk


UNMET_CLASSES = (
    "oracle_gap",
    "product_violation",
    "expectation_defect",
    "observation_gap",
)
NOT_EXAMINED_REASONS = ("unobservable", "unstable", "other")
FLOOR_CLASSES = ("loss", "silent-wrong", "security")


@dataclass(frozen=True)
class ExaminationMetrics:
    iteration: int
    unmet_must: Mapping[str, int]
    unmet_should: Mapping[str, int]
    not_examined: Mapping[str, int]
    waived_by: Mapping[str, int]
    notes: int
    floors: Mapping[str, int]

    @classmethod
    def of(
        cls,
        iteration: int,
        verdicts: Mapping[str, Mapping],
        should_ids: Iterable[str],
        notes: Sequence[Mapping],
        findings: Sequence[Mapping],
    ) -> ExaminationMetrics:
        if iteration < 1:
            raise ValueError("an examination iteration is numbered from 1")
        should = frozenset(should_ids)
        unmet_must = dict.fromkeys(UNMET_CLASSES, 0)
        unmet_should = dict.fromkeys(UNMET_CLASSES, 0)
        not_examined = dict.fromkeys(NOT_EXAMINED_REASONS, 0)
        waived: Counter[str] = Counter()
        for identity, verdict in verdicts.items():
            kind = verdict["verdict"]
            if kind == "unmet":
                target = unmet_should if identity in should else unmet_must
                target[verdict["class"]] += 1
            elif kind == "not_examined":
                reason = verdict["reason"].strip()
                key = reason if reason in NOT_EXAMINED_REASONS else "other"
                not_examined[key] += 1
            if "waiver" in verdict:
                waived[verdict["waiver"]["by"]] += 1
        floors = dict.fromkeys(FLOOR_CLASSES, 0)
        for finding in findings:
            floors[finding["floor"]] += 1
        return cls(
            iteration=iteration,
            unmet_must=unmet_must,
            unmet_should=unmet_should,
            not_examined=not_examined,
            waived_by=dict(sorted(waived.items())),
            notes=len(notes),
            floors=floors,
        )

    def line(self, rewalk: ExaminationRewalk) -> str:
        iteration = "first" if self.iteration == 1 else f"repair {self.iteration - 1}"
        return (
            f"examination iteration {iteration}; "
            f"unmet must {_counts(self.unmet_must)}; "
            f"unmet should {_counts(self.unmet_should)}; "
            f"not examined {_counts(self.not_examined)}; "
            f"waived by author {_authors(self.waived_by)}; "
            f"notes outside the list {self.notes} (kind not recorded); "
            f"floor findings {_counts(self.floors)}; "
            f"{rewalk.words(self.iteration)}."
        )


def _counts(counts: Mapping[str, int]) -> str:
    return ", ".join(f"{name} {count}" for name, count in counts.items())


def _authors(waived: Mapping[str, int]) -> str:
    return ", ".join(f"{name} {count}" for name, count in waived.items()) or "none"
