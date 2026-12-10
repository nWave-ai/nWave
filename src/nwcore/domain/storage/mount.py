"""The mounts of the operating system and the one mount whose file system decides a path.

Values only: the mount table text is read by nwcore.storage.volume and passed in here.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Mount:
    point: str
    fstype: str
    source: str
    options: str = ""

    @property
    def upperdir(self) -> str | None:
        """The upper directory of an overlay mount: where its writes land, read from the super options."""
        for option in self.options.split(","):
            key, _, value = option.partition("=")
            if key == "upperdir" and value:
                return _unescape(value)
        return None


def parse_mount_table(text: str) -> tuple[Mount, ...]:
    """The mounts of a mountinfo table; a line that does not have the kernel's layout is skipped, never guessed."""
    mounts: list[Mount] = []
    for line in text.splitlines():
        left, separator, right = line.partition(" - ")
        fields = left.split(" ")
        tail = right.split(" ")
        if not separator or len(fields) < 5 or len(tail) < 2:
            continue
        mounts.append(
            Mount(
                point=_unescape(fields[4]),
                fstype=tail[0],
                source=tail[1],
                options=tail[2] if len(tail) > 2 else "",
            )
        )
    return tuple(mounts)


def mount_of(path: str, mounts: tuple[Mount, ...]) -> Mount | None:
    """The mount that holds path: the one whose point is the longest path prefix of it, or None when none holds it."""
    holders = [mount for mount in mounts if _holds(mount.point, path)]
    if not holders:
        return None
    return max(holders, key=lambda mount: len(mount.point))


def judged_mount(path: str, mounts: tuple[Mount, ...]) -> Mount | None:
    """The mount whose file system decides the path: the holder itself, or for an overlay the mount of its upper directory.

    An overlay writes into its upper directory, so that directory's file system is the memory the policy protects; its
    lower directories are read-only and are not judged. An overlay with no upper directory, or whose upper directory no
    mount holds, has no judged mount, which the verdict reports as unverified.
    """
    holder = mount_of(path, mounts)
    if holder is None or holder.fstype != "overlay":
        return holder
    upper = holder.upperdir
    if upper is None:
        return None
    return mount_of(upper, mounts)


def _holds(point: str, path: str) -> bool:
    if point == "/":
        return path.startswith("/")
    return path == point or path.startswith(point.rstrip("/") + "/")


def _unescape(text: str) -> str:
    return (
        text.replace("\\040", " ")
        .replace("\\011", "\t")
        .replace("\\012", "\n")
        .replace("\\134", "\\")
    )
