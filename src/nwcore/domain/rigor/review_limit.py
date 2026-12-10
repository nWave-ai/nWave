"""The review rounds a delivery admits: the default, the lowest and the highest, and the texts that print them."""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.rigor.limits_refusal import LimitsRefusal
from nwcore.result.outcome import Built, Refused


@dataclass(frozen=True)
class ReviewLimit:
    """The review rounds: a whole number from lowest to highest, with the default used when none is stated."""

    default: int
    lowest: int
    highest: int

    @classmethod
    def from_section(cls, section: object) -> Built[ReviewLimit] | Refused:
        if type(section) is not dict:
            return LimitsRefusal.damaged("the review section is not a JSON object")
        for key in ("default", "lowest", "highest"):
            if key not in section:
                return LimitsRefusal.damaged(f"the key review.{key} is missing")
            value = section[key]
            if type(value) is not int:
                return LimitsRefusal.damaged(f"review.{key} is not a whole number")
        default, lowest, highest = (
            section["default"],
            section["lowest"],
            section["highest"],
        )
        if lowest > highest:
            return LimitsRefusal.damaged("review.lowest is above review.highest")
        if not lowest <= default <= highest:
            return LimitsRefusal.damaged(
                "review.default lies outside review.lowest to review.highest"
            )
        return Built(cls(default, lowest, highest))

    def accepts(self, value: object) -> bool:
        """True for a whole number in range; every other argument is refused."""
        return type(value) is int and self.lowest <= value <= self.highest

    def resolve(self, repository: int | None, global_: int | None) -> tuple[int, str]:
        """The rounds in effect with their source: project over global over the catalog default."""
        if repository is not None:
            return (repository, "project")
        if global_ is not None:
            return (global_, "global")
        return (self.default, "built-in default")

    def range_text(self) -> str:
        return f"{self.lowest} to {self.highest}"

    def numbers_text(self) -> str:
        return ", ".join(str(number) for number in range(self.lowest, self.highest + 1))

    def span_text(self) -> str:
        return f"{self.lowest}-{self.highest}"
