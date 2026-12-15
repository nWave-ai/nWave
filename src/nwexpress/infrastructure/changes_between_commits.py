"""Reads, from a git repository, the files that differ between two commits, with their modes and their bytes.

Git is optional: any failure to answer is a reason (never an exception, never a silent pass), so the review gate keeps its
refusal. Renames are not detected (`--no-renames`): a rename is a deletion and an addition, and neither is prose. A file
larger than MAX_BYTES, or whose name is not UTF-8, is not read and becomes a reason. A side whose mode is not a regular
file (a symbolic link, a submodule) carries no bytes of its own; its mode alone defeats the proof.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.git.git_run import GitNotRun
from nwcore.git.invoke import invoke
from nwcore.review.file_change import REGULAR_MODES, FileChange
from nwcore.review.file_reason import FileReason
from nwexpress.infrastructure.commit_changes import CommitChanges


if TYPE_CHECKING:
    from pathlib import Path

TIMEOUT_S = 60
MAX_BYTES = 1_048_576
ABSENT_MODE = "000000"
HISTORY = "(history)"

_Entry = tuple[str, str | None, str | None, str, str]


def read_changes(root: Path, old: str, new: str) -> CommitChanges | FileReason:
    """The changes from commit old to commit new, or the reason git could not give them."""
    raw = _git(
        root,
        (
            "diff",
            "--raw",
            "-z",
            "--no-renames",
            "--no-abbrev",
            "--no-ext-diff",
            old,
            new,
        ),
    )
    if isinstance(raw, FileReason):
        return raw
    entries = _entries(raw)
    if isinstance(entries, FileReason):
        return entries
    wanted = sorted({sha for entry in entries for sha in _blobs(entry)})
    sizes = _sizes(root, wanted)
    if isinstance(sizes, FileReason):
        return sizes
    readable = [sha for sha in wanted if sizes[sha] <= MAX_BYTES]
    contents = _contents(root, readable)
    if isinstance(contents, FileReason):
        return contents
    files: list[FileChange] = []
    unread: list[FileReason] = []
    for path, old_mode, new_mode, old_sha, new_sha in entries:
        big = [
            sha for sha in (old_sha, new_sha) if sha in sizes and sizes[sha] > MAX_BYTES
        ]
        if big:
            unread.append(
                FileReason(
                    path, f"the file is larger than {MAX_BYTES} bytes and was not read"
                )
            )
            continue
        files.append(
            FileChange(
                path,
                old_mode,
                new_mode,
                _side(old_mode, old_sha, contents),
                _side(new_mode, new_sha, contents),
            )
        )
    return CommitChanges(tuple(files), tuple(unread))


def _git(
    root: Path, arguments: tuple[str, ...], stdin: bytes = b""
) -> bytes | FileReason:
    completed = invoke(
        root, arguments, environment=None, timeout=TIMEOUT_S, stdin=stdin
    )
    if isinstance(completed, GitNotRun) or completed.code != 0:
        return FileReason(
            HISTORY,
            f"git could not read the change ({' '.join(arguments[:2])} did not complete)",
        )
    return completed.stdout


def _entries(raw: bytes) -> tuple[_Entry, ...] | FileReason:
    """Each changed file as (path, old mode, new mode, old sha, new sha); a mode of an absent side is None."""
    fields = raw.split(b"\0")
    entries: list[_Entry] = []
    for meta, name in zip(fields[0::2], fields[1::2], strict=False):
        try:
            path = name.decode("utf-8")
            old_mode, new_mode, old_sha, new_sha, _status = (
                meta.decode("ascii").lstrip(":").split(" ")
            )
        except (UnicodeDecodeError, ValueError):
            return FileReason(
                HISTORY,
                "a changed file name is not UTF-8, or git printed a change this tool cannot read",
            )
        entries.append(
            (
                path,
                None if old_mode == ABSENT_MODE else old_mode,
                None if new_mode == ABSENT_MODE else new_mode,
                old_sha,
                new_sha,
            )
        )
    return tuple(entries)


def _blobs(entry: _Entry) -> tuple[str, ...]:
    _path, old_mode, new_mode, old_sha, new_sha = entry
    return tuple(
        sha
        for mode, sha in ((old_mode, old_sha), (new_mode, new_sha))
        if mode in REGULAR_MODES
    )


def _sizes(root: Path, shas: list[str]) -> dict[str, int] | FileReason:
    if not shas:
        return {}
    answer = _git(
        root,
        ("cat-file", "--batch-check"),
        "".join(f"{sha}\n" for sha in shas).encode("ascii"),
    )
    if isinstance(answer, FileReason):
        return answer
    sizes: dict[str, int] = {}
    for sha, line in zip(
        shas, answer.decode("ascii", "replace").splitlines(), strict=False
    ):
        words = line.split()
        if len(words) != 3 or words[1] != "blob":
            return FileReason(HISTORY, f"git could not give the size of object {sha}")
        sizes[sha] = int(words[2])
    return sizes


def _contents(root: Path, shas: list[str]) -> dict[str, bytes] | FileReason:
    if not shas:
        return {}
    answer = _git(
        root,
        ("cat-file", "--batch"),
        "".join(f"{sha}\n" for sha in shas).encode("ascii"),
    )
    if isinstance(answer, FileReason):
        return answer
    contents: dict[str, bytes] = {}
    position = 0
    for sha in shas:
        end = answer.find(b"\n", position)
        words = answer[position:end].split() if end >= 0 else []
        if len(words) != 3 or words[1] != b"blob":
            return FileReason(HISTORY, f"git could not give the bytes of object {sha}")
        size = int(words[2])
        contents[sha] = answer[end + 1 : end + 1 + size]
        position = end + 1 + size + 1
    return contents


def _side(mode: str | None, sha: str, contents: dict[str, bytes]) -> bytes | None:
    """The bytes of one side: None when the file is absent there, empty when the side is not a regular file."""
    if mode is None:
        return None
    return contents.get(sha, b"") if mode in REGULAR_MODES else b""
