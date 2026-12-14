"""The archive digest of a plugin: the SHA-256 of the bytes of the zip fetched for the commit.

A person approves this digest and a changed archive is refused on it, so any change of the zip, inside or outside the plugin
folder and any recompression, is a different digest.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from nwexpress.domain.plugin_source.sha256_text import is_sha256_hex


@dataclass(frozen=True)
class ArchiveDigest:
    value: str

    def __post_init__(self) -> None:
        if not is_sha256_hex(self.value):
            raise ValueError(f"not an archive digest: {self.value!r}")


def archive_digest_of(archive: bytes) -> ArchiveDigest:
    return ArchiveDigest(hashlib.sha256(archive).hexdigest())


def archive_digest_of_text(text: str) -> ArchiveDigest | None:
    return ArchiveDigest(text) if is_sha256_hex(text) else None
