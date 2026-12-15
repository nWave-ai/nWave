"""The tree digest of a plugin: the part fingerprint of the files under plugin/, after the archive is unpacked.

The loader compares it with the installed copy at every load. It covers the names and the bytes of the plugin's own files only,
so a change of the zip framing or of a file outside plugin/ leaves it as it was. The fingerprint is the one the kit records use.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwexpress.domain.kit import part_fingerprint
from nwexpress.domain.plugin_source.sha256_text import is_sha256_hex


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class TreeDigest:
    value: str

    def __post_init__(self) -> None:
        if not is_sha256_hex(self.value):
            raise ValueError(f"not a tree digest: {self.value!r}")


def tree_digest_of(files: Mapping[str, bytes]) -> TreeDigest:
    return TreeDigest(part_fingerprint(files))


def tree_digest_of_text(text: str) -> TreeDigest | None:
    return TreeDigest(text) if is_sha256_hex(text) else None
