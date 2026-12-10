"""The proof that an accepted review was carried over a prose-only change, as the review log keeps it.

An accepted verdict judged the candidate `accepted`; a later candidate differs from it only in prose, proven file by file
from the two trees. The line names both identities and, one per line, each changed file with the kind of its proof, so the
carry can be audited from the log alone. It is not a verdict and not a round: no reviewer judged the later candidate.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.prose_only import ProseOnly


@dataclass(frozen=True)
class Carried:
    seq: int
    recorded_at: str
    accepted: str
    observed: str
    files: str

    @classmethod
    def of(
        cls, seq: int, recorded_at: str, accepted: str, observed: str, proof: ProseOnly
    ) -> Carried:
        """The line for a proof: each file on its own line as its kind, a space and its path."""
        files = "\n".join(f"{item.kind.value} {item.path}" for item in proof.files)
        return cls(seq, recorded_at, accepted, observed, files)

    def describe(self) -> str:
        count = len(self.files.splitlines())
        return f"accepted review of {self.accepted} carried to {self.observed} over {count} prose-only file(s)"
