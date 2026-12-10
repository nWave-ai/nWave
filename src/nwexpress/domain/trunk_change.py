"""A chosen test the trunk took out of the candidate, with the trunk commit that changed its file and the replacements it suggests.

The replacements are suggestions only: tests the same trunk commit left in the folder of the removed file. Naming them does not
certify them. The equivalence record stays incomplete until a named replacement passes on the candidate and on the trunk tip.
"""

from __future__ import annotations

from dataclasses import dataclass


NO_EQUIVALENT = "none: no equivalent on the trunk"


@dataclass(frozen=True)
class TrunkChange:
    test: str
    path: str
    commit: str
    subject: str
    replacements: tuple[str, ...]

    def describe(self) -> str:
        suggested = ", ".join(self.replacements) if self.replacements else NO_EQUIVALENT
        return (
            f"{self.test} changed on the trunk, not by this slice: its file {self.path} "
            f"was changed by trunk commit {self.commit} ({self.subject}); "
            f"suggested replacement(s), not yet verified: {suggested}"
        )
