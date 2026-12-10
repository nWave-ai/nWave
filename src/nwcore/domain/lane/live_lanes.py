"""The live lanes of a repository, read from the text of `git worktree list --porcelain -z`.

The first record is the main checkout and is not a lane; every other record is a linked worktree, and its lane name is the
last segment of its folder. Pure: the listing text is passed in by the adapter that ran git.
"""

from __future__ import annotations

from nwcore.domain.arguments.checks import exact_text, exact_texts, refused_by_value


@refused_by_value
def live_lane_names(listing: str) -> tuple[str, ...]:
    """The names of the linked worktrees in the listing, in git's order. The main checkout is the first record."""
    text = exact_text(listing, "live_lane_names", "listing")
    records = [record for record in text.split("\x00\x00") if record]
    names: list[str] = []
    for record in records[1:]:
        for field in record.split("\x00"):
            if field.startswith("worktree "):
                folder = field[len("worktree ") :].rstrip("/")
                names.append(folder.rsplit("/", 1)[-1])
                break
    return tuple(names)


@refused_by_value
def live_lanes_text(names: tuple[str, ...]) -> str:
    """The line a lane verb prints after its own line: the count and the names of the live lanes."""
    admitted = exact_texts(names, tuple, "live_lanes_text", "names")
    if not admitted:
        return "live lanes: 0"
    return f"live lanes: {len(admitted)} ({', '.join(admitted)})"
