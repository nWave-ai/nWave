"""The outcome of one named replacement of a chosen test the trunk took out.

A taken-out test is cleared only by its named replacement, and only when that replacement passed in the candidate's green run and
in the trunk-tip run. A replacement that did not pass on either tree, or was not run there, leaves the test unverified, and the
reason names the tree.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any


if TYPE_CHECKING:
    from collections.abc import Mapping


CANDIDATE_REASON = "did not pass on the candidate, or was not run there"
TRUNK_TIP_REASON = "did not pass on the trunk tip, or was not run there"


@dataclass(frozen=True)
class NamedReplacement:
    test: str
    replacement: str
    cleared: bool
    reason: str

    @classmethod
    def judge(
        cls,
        test: str,
        replacement: str,
        *,
        missing_on_candidate: bool,
        missing_on_trunk_tip: bool,
    ) -> NamedReplacement:
        """Cleared when the replacement passed on both trees; otherwise the reason names each tree it did not pass on."""
        reasons = []
        if missing_on_candidate:
            reasons.append(CANDIDATE_REASON)
        if missing_on_trunk_tip:
            reasons.append(TRUNK_TIP_REASON)
        return cls(test, replacement, not reasons, "; ".join(reasons))

    def as_value(self) -> dict[str, Any]:
        """The outcome as craft's record holds it."""
        return {
            "test": self.test,
            "replacement": self.replacement,
            "cleared": self.cleared,
            "reason": self.reason,
        }

    @classmethod
    def from_value(cls, value: Mapping[str, Any]) -> NamedReplacement:
        """The outcome craft recorded for one named replacement, read back as the record holds it."""
        return cls(
            str(value["test"]),
            str(value["replacement"]),
            bool(value["cleared"]),
            str(value.get("reason") or ""),
        )
