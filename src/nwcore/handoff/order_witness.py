"""The witness a dependant keeps for one upstream step: the count of that step's records when the dependant was written."""

from dataclasses import dataclass


@dataclass(frozen=True)
class OrderWitness:
    revision: int

    def __post_init__(self) -> None:
        if self.revision < 0:
            raise ValueError(
                f"WHAT: the order witness revision is {self.revision}, a negative count. WHY: a witness counts the "
                "records of an upstream step, and no count is negative. HOW: construct the witness with the number of "
                "records of the upstream step when the dependant was written, zero when there were none."
            )
