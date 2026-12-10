from dataclasses import dataclass

from nwcore.result.defect import Defect


@dataclass(frozen=True)
class Refusal:
    first: Defect
    rest: tuple[Defect, ...] = ()

    def __post_init__(self):
        if (
            not isinstance(self.first, Defect)
            or not isinstance(self.rest, tuple)
            or any(not isinstance(d, Defect) for d in self.rest)
        ):
            raise TypeError(
                "Refusal requires a first defect and an immutable tuple of defects"
            )
        identities = tuple(defect.identity for defect in self.defects)
        if len(set(identities)) != len(identities):
            raise ValueError(
                "Refusal requires one defect per identity; use checked to combine reasons"
            )

    @property
    def defects(self) -> tuple[Defect, ...]:
        return (self.first, *self.rest)
