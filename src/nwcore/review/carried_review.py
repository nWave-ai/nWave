"""The proof that an accepted review was carried over a change that needs no new round, as the review log keeps it.

An accepted verdict judged the candidate `accepted`; a later candidate differs from it only in prose, or only by the fix of
the form findings the review named, proven file by file from the two trees. The line names both identities and, one per line,
each changed file with the kind of its proof, so the carry can be audited from the log alone. It is not a verdict and not a
round: no reviewer judged the later candidate.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.review.form_fix_only import FormFixOnly
    from nwcore.review.prose_only import ProseOnly

FORM_FIX_KIND = "form-fix"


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

    @classmethod
    def of_form(
        cls,
        seq: int,
        recorded_at: str,
        accepted: str,
        observed: str,
        proof: FormFixOnly,
    ) -> Carried:
        """The line for a form fix: each file on its own line as the word form-fix, a space and its path."""
        files = "\n".join(f"{FORM_FIX_KIND} {path}" for path in proof.files)
        return cls(seq, recorded_at, accepted, observed, files)

    def describe(self) -> str:
        lines = self.files.splitlines()
        if lines and all(line.startswith(f"{FORM_FIX_KIND} ") for line in lines):
            return f"accepted review of {self.accepted} carried to {self.observed} over a fix of the form findings in {len(lines)} file(s)"
        return f"accepted review of {self.accepted} carried to {self.observed} over {len(lines)} prose-only file(s)"
