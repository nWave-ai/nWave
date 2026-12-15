"""The identity of a candidate: the commit it is, or the digest of the files that make it up.

A reviewer's packet names a candidate by this identity, and a verdict holds for exactly one of them. The value is
pure: it reads no repository and no file. The constructors are parse_identity (the text a packet prints, read back),
commit_identity (the full hash of a commit) and tree_digest (the listed files of a tree).

What the tree digest covers: for each listed entry, the UTF-8 bytes of its path, its kind (a regular file is the default and
adds nothing, so an all-regular tree keeps its digest; an executable, symlink, submodule or unsupported entry names its kind)
and the bytes of its content, or the absence of the file. Each part is length-prefixed, so no two trees share one byte
stream. The order in which the entries are given does not change the digest. A change of kind or mode is a new identity.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeAlias

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Iterable


IDENTITY_SHAPE = "commit:HASH or tree:HASH, as the packet prints it"
_HASH = re.compile(r"[0-9a-f]{40,64}")


@dataclass(frozen=True)
class Commit:
    """The identity of a committed tree: the full hash of its commit."""

    revision: str

    def __post_init__(self) -> None:
        if not _HASH.fullmatch(self.revision):
            raise ValueError(
                f"a commit identity needs 40 to 64 lowercase hex digits, got {self.revision!r}"
            )

    @property
    def text(self) -> str:
        return f"commit:{self.revision}"


@dataclass(frozen=True)
class TreeDigest:
    """The identity of a tree state: the SHA-256 digest of its listed files."""

    digest: str

    def __post_init__(self) -> None:
        if not _HASH.fullmatch(self.digest):
            raise ValueError(
                f"a tree identity needs 40 to 64 lowercase hex digits, got {self.digest!r}"
            )

    @property
    def text(self) -> str:
        return f"tree:{self.digest}"


Identity: TypeAlias = Commit | TreeDigest


def parse_identity(text: str) -> Built[Identity] | Refused:
    """The identity a text names, with surrounding space ignored; a text that names none is refused."""
    tag, separator, value = text.strip().partition(":")
    if not separator or tag not in ("commit", "tree"):
        return refuse(
            what=f"the text {text!r} names no candidate identity",
            why="a packet and a verdict name one candidate by a tag and a hash; a text without a known tag names none",
            how=f"write {IDENTITY_SHAPE}; for a commit, run git rev-parse HEAD and write commit:<that hash>",
        )
    if not _HASH.fullmatch(value):
        return refuse(
            what=f"the text {text!r} carries no hash of 40 to 64 lowercase hex digits",
            why="a hash of another length or case is not the name of any commit or tree digest that git or nwexpress produces",
            how=f"write {IDENTITY_SHAPE} with the full lowercase hash",
        )
    return Built(Commit(value) if tag == "commit" else TreeDigest(value))


def commit_identity(revision: str) -> Built[Identity] | Refused:
    """The identity of a commit, from the hash git prints for it; a text that is not a full hash is refused."""
    return parse_identity(f"commit:{revision.strip()}")


Entry: TypeAlias = "tuple[str, bytes | None] | tuple[str, str, bytes | None]"


def tree_digest(files: Iterable[Entry]) -> TreeDigest:
    """The identity of a tree state: a digest over every listed path, its kind and its content, in a canonical order.

    An entry is (path, content) for a regular file, or (path, kind, content) for any other kind of entry: "executable",
    "symlink" (content is the link's target text), "submodule" or "unsupported" (content is None). A path whose content
    is None is a file the listing names but the tree no longer holds; it counts, so a deleted file is a change. A regular
    file's digest is the one a two-part entry always gave, so an all-regular tree keeps its identity.
    """
    digest = hashlib.sha256()
    for path, kind, content in sorted(
        (_entry(entry) for entry in files), key=_entry_order
    ):
        name = path.encode("utf-8", errors="surrogateescape")
        digest.update(f"{len(name)}:".encode())
        digest.update(name)
        if kind != "regular":
            digest.update(f"kind={kind};".encode())
        if content is None:
            digest.update(b"absent;")
            continue
        digest.update(f"{len(content)}:".encode())
        digest.update(content)
    return TreeDigest(digest.hexdigest())


def _entry(entry: tuple) -> tuple[str, str, bytes | None]:
    if len(entry) == 2:
        path, content = entry
        return (path, "regular", content)
    path, kind, content = entry
    return (path, kind, content)


def _entry_order(entry: tuple[str, str, bytes | None]) -> tuple[str, str, bool, bytes]:
    path, kind, content = entry
    return (path, kind, content is not None, content or b"")
