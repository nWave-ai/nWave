"""Whether a documents place lies inside a protected folder, decided on path segments (pure).

The shell gives the real path of each place and of each protected folder, relative to the repository, as segments. A
place is protected when its leading segments equal the segments of a protected folder: docs/guides-notes is not inside
docs/guides, because the segments differ, not the text.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from collections.abc import Iterable


ProtectedFolder = tuple[str, tuple[str, ...]]


def protected_by(
    place: tuple[str, ...], folders: Iterable[ProtectedFolder]
) -> str | None:
    """The configured text of the first protected folder the place lies inside, or None.

    Each folder is its configured text and its real segments. An empty place (the repository root itself) is inside no
    folder unless a folder is the repository root, which the configuration check never admits.
    """
    for text, parts in folders:
        if parts and place[: len(parts)] == parts:
            return text
    return None


def placement_defect(key: str, real: str, protected: str, protected_key: str) -> Defect:
    """The refusal of a place: WHAT names the key and the real place, WHY the protection, HOW the fix."""
    return Defect(
        f"DestinationProtected: {key} resolves to {real}",
        f"{real} is inside the protected folder {protected} that {protected_key} lists, so a document "
        "written there would overwrite it or be published as product prose.",
        f"Set {key} in the configuration to a folder outside the protected folders, or remove {protected} "
        f"from {protected_key} if it is not published prose.",
    )
