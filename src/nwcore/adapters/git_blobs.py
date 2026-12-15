"""The committed bytes of paths at a commit, read through one git query per tree listing and one per distinct blob.

The query is passed in: it runs one git call with the given arguments and returns its output or its refusal, so this module
starts no process and names no tool. A path the commit does not hold has no bytes (None), and a path listed twice is read once.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    GitQuery = Callable[[tuple[str, ...]], Built[bytes] | Refused]


def head_blobs(
    query: GitQuery, head: str, paths: Sequence[str]
) -> Built[tuple[tuple[str, bytes | None], ...]] | Refused:
    """Each path with its committed bytes at head, in the order given; None is a path the commit does not hold."""
    if not paths:
        return Built(())
    listed = query(
        ("--literal-pathspecs", "ls-tree", "-rz", "--full-tree", head, "--", *paths)
    )
    if isinstance(listed, Refused):
        return listed
    oids: dict[str, str] = {}
    for row in listed.value.split(b"\0"):
        if not row:
            continue
        metadata, path = row.split(b"\t", 1)
        oids[path.decode("utf-8", "surrogateescape")] = metadata.split()[2].decode(
            "ascii"
        )
    blobs: dict[str, bytes] = {}
    for oid in set(oids.values()):
        content = query(("cat-file", "blob", oid))
        if isinstance(content, Refused):
            return content
        blobs[oid] = content.value
    return Built(tuple((path, blobs.get(oids.get(path))) for path in paths))
