"""One examine level: its name, the repair rounds it grants, and the text every surface prints for it."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.rigor.plain_text import PlainText


@dataclass(frozen=True)
class ExamineLevel:
    """One examine level: its name and the repair rounds it grants, and nothing else.

    A level limits how many examinations a delivery admits, the same way review rounds limit review
    rounds. An examination has no clock.
    """

    name: str
    repair_rounds: int

    @property
    def examinations(self) -> int:
        return 1 + self.repair_rounds

    def describe(self) -> str:
        """The examinations and repair rounds the level grants."""
        examinations = f"{self.examinations} examination" + (
            "" if self.examinations == 1 else "s"
        )
        if self.repair_rounds == 0:
            repairs = "no repair round"
        else:
            repairs = f"{self.repair_rounds} repair round" + (
                "" if self.repair_rounds == 1 else "s"
            )
        return f"{examinations}, {repairs}"

    def line(self, source: str) -> str:
        """The examine level line: the name, where its value comes from, what it stands for."""
        return f"examine level: {PlainText.of(self.name)} ({PlainText.of(source)}) - {self.describe()}"
