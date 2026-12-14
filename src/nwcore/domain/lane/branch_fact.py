from dataclasses import dataclass


@dataclass(frozen=True)
class BranchFact:
    """One local branch, as the adapter read it: its name and whether it holds commits the trunk does not."""

    name: str
    holds: bool
