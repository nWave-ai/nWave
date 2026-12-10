"""The state of the chosen tests the trunk took out, as craft recorded it: the one reader that the handoff check and the packet share.

craft writes the state into its record; the handoff check and the packet's could-not-verify line both read it through here, so
they cannot disagree about which taken-out test is still unverified, nor about why a named replacement did not clear it. A
record that craft did not write whole (it names taken-out tests but has no unverified list) is malformed: it is refused, never
read as having nothing unresolved.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nwexpress.domain.named_replacement import NamedReplacement


if TYPE_CHECKING:
    from collections.abc import Mapping


class MalformedTrunkMoved(ValueError):
    """craft's trunk_moved value is nonempty but lacks the unverified list, so it cannot say what is unresolved."""


@dataclass(frozen=True)
class TrunkMoved:
    unverified: tuple[str, ...]
    failed: tuple[NamedReplacement, ...]

    @classmethod
    def from_record(cls, recorded: Mapping[str, Any] | None) -> TrunkMoved:
        """The unverified tests of craft's trunk_moved value, and the named replacements that did not clear theirs.

        An absent or empty record names none. A nonempty record must carry an unverified list of test names, and any replacements
        as a list; anything else is malformed and raises MalformedTrunkMoved, so no caller reads it as having nothing unresolved.
        """
        if not recorded:
            return cls((), ())
        if "unverified" not in recorded:
            raise MalformedTrunkMoved(
                "craft's trunk_moved record has no 'unverified' list, so the taken-out tests cannot be read"
            )
        unverified = recorded["unverified"]
        if not isinstance(unverified, list) or not all(
            isinstance(name, str) for name in unverified
        ):
            raise MalformedTrunkMoved(
                "craft's trunk_moved record has an 'unverified' value that is not a list of test names, so the taken-out tests cannot be read"
            )
        replacements = recorded.get("replacements", [])
        if not isinstance(replacements, list):
            raise MalformedTrunkMoved(
                "craft's trunk_moved record has a 'replacements' value that is not a list, so the named replacements cannot be read"
            )
        outcomes = (NamedReplacement.from_value(item) for item in replacements)
        return cls(
            tuple(unverified), tuple(item for item in outcomes if not item.cleared)
        )
