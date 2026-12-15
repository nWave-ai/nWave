"""migrate_release_numbers: clears release numbers from the phase and epic of stored items, once.

Pure: the input is not changed, and every other field stays as it is. Running it again changes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwboard.release.release_number import ReleaseNumber


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


def migrate_release_numbers(
    items: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """The stored items with every release number cleared from phase and epic, and how many items changed."""
    migrated: list[dict[str, Any]] = []
    moved = 0
    for item in items:
        changed = dict(item)
        if ReleaseNumber.parse(changed.get("phase")) is not None:
            changed["phase"] = ""
        if ReleaseNumber.parse(changed.get("epic")) is not None:
            changed["epic"] = None
        if changed != dict(item):
            moved += 1
        migrated.append(changed)
    return migrated, moved
