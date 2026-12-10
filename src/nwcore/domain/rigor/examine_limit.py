"""The examine levels a delivery admits: the default level, the levels in order, and the words that name them."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.rigor.limits_refusal import LimitsRefusal
from nwcore.examine.examine_level import ExamineLevel
from nwcore.result.outcome import Built, Refused


NUMBER_WORDS = (
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
)


@dataclass(frozen=True)
class ExamineLimit:
    """The examine levels in the catalog's order, and the default one a run takes when none is stated."""

    default: str
    levels: tuple[ExamineLevel, ...]

    @classmethod
    def from_section(cls, section: object) -> Built[ExamineLimit] | Refused:
        if type(section) is not dict:
            return LimitsRefusal.damaged("the examine section is not a JSON object")
        for key in ("default", "levels"):
            if key not in section:
                return LimitsRefusal.damaged(f"the key examine.{key} is missing")
        raw_levels = section["levels"]
        if type(raw_levels) is not list or not raw_levels:
            return LimitsRefusal.damaged("examine.levels is not a non-empty list")
        levels: list[ExamineLevel] = []
        for entry in raw_levels:
            if (
                type(entry) is not dict
                or "name" not in entry
                or "repair_rounds" not in entry
            ):
                return LimitsRefusal.damaged(
                    "an examine.levels entry lacks name or repair_rounds"
                )
            name, rounds = entry["name"], entry["repair_rounds"]
            if type(name) is not str or not name:
                return LimitsRefusal.damaged("an examine level name is not text")
            if type(rounds) is not int:
                return LimitsRefusal.damaged(
                    "a level's repair_rounds is not a whole number"
                )
            if rounds < 0:
                return LimitsRefusal.damaged("a level's repair_rounds is negative")
            levels.append(ExamineLevel(name, rounds))
        names = [level.name for level in levels]
        if len(set(names)) != len(names):
            return LimitsRefusal.damaged("two examine levels share a name")
        default = section["default"]
        if type(default) is not str or default not in names:
            return LimitsRefusal.damaged(
                "examine.default names no level of examine.levels"
            )
        return Built(cls(default, tuple(levels)))

    def named(self, name: object) -> ExamineLevel | None:
        """The level the catalog names this way; None for any name it does not hold, and for any other argument."""
        if type(name) is not str:
            return None
        for level in self.levels:
            if level.name == name:
                return level
        return None

    def resolve(self, repository: str | None, global_: str | None) -> tuple[str, str]:
        """The level in effect with its source: project over global over the catalog default."""
        if repository is not None:
            return (repository, "project")
        if global_ is not None:
            return (global_, "global")
        return (self.default, "built-in default")

    def names(self) -> tuple[str, ...]:
        return tuple(level.name for level in self.levels)

    def names_text(self) -> str:
        return ", ".join(self.names())

    def and_text(self) -> str:
        return self._joined("and")

    def or_text(self) -> str:
        return self._joined("or")

    def and_current_text(self) -> str:
        return f"{self.names_text()} and current"

    def choices_text(self) -> str:
        return f"{self.names_text()} or current"

    def pipe_text(self) -> str:
        return "|".join(self.names())

    def longest_name(self) -> str:
        """The level that grants the most repair rounds; the first of equal ones in catalog order."""
        return max(self.levels, key=lambda level: level.repair_rounds).name

    def count_word(self) -> str:
        count = len(self.levels)
        return NUMBER_WORDS[count] if count < len(NUMBER_WORDS) else str(count)

    def _joined(self, conjunction: str) -> str:
        names = self.names()
        if len(names) == 1:
            return names[0]
        return f"{', '.join(names[:-1])} {conjunction} {names[-1]}"
