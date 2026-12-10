"""The length floors of a workspace: the profile of the version its frozen schema declares in its first line.

The copy is written at init from a shipped file and is never changed by the tool, so its first line names the version
it was written as. A copy that names no version this tool knows is refused with what, why and how: a guessed profile
would check the record more loosely or more strictly than the schema says.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwexpress.infrastructure.workspace import Workspace


def floors_of_workspace(workspace: Workspace) -> LengthFloors:
    """The floors the workspace's frozen schema declares; a schema that names no known version is refused."""
    try:
        content = workspace.schema_path.read_bytes()
    except OSError as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the workspace schema {workspace.schema_path} cannot be read: {error}",
            why="the length floors of the record come from the version the schema declares, so nothing can be checked without it",
            how="run init again with --feature <feature> --repo-root <repository root> to copy the schema in",
        ) from None
    floors = LengthFloors.declared_by(content)
    if floors is None:
        first_line = content.split(b"\n", 1)[0].decode("utf-8", "replace")
        raise Refusal(
            refusal_id=RefusalId.PART_INVALID,
            what=f"the workspace schema declares no version this tool knows: its first line is '{first_line}'",
            why="the length floors are the ones of the version the schema declares; a guessed profile would check the record more loosely or more strictly than the schema says",
            how="init a workspace from a shipped schema (nwexpress init --feature <feature> --repo-root <repository root>), or read this workspace with the release that wrote it",
        )
    return floors
