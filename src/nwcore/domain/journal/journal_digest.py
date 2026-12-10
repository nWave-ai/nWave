"""The digest of a journal's exact content: the sha256 of the bytes the engine read, the empty journal's digest for no bytes.

An append carries the digest of the content its record was decided on. The default writer computes the digest of the journal file
under the lock and refuses with JournalChanged, before any write, when it differs. Two journals at the same position with
different history have different digests, so a reader and a writer on different journals are refused.

The same digest names the bytes of any file a record must pin, so every sha256 of content in nwcore is this function.
"""

from __future__ import annotations

import hashlib


def digest_of(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def digest_or_none(content: bytes | None) -> str | None:
    """The digest of the bytes, or None when there are none (an absent file)."""
    return None if content is None else digest_of(content)


def short(digest: str) -> str:
    """The first twelve characters of a digest, for the words of a refusal."""
    return digest[:12]
