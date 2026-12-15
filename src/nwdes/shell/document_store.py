"""The nwdes document strategy: every whole file nwdes reads or writes (handoff.json, a brief, an ADR, a rounds record)
is one document of the state store port, held as bytes.

A write is one exclusive session of that store: the record is the new bytes, the fold keeps them, and the engine's one
atomic write replaces the file. The session lock is the document itself, so a write creates no file beside the documents
(the effects law names the outputs as the only files a build writes). A read returns the bytes or the typed Missing or
Unreadable value the verbs already report.
"""

from __future__ import annotations

import errno
import os
from typing import TYPE_CHECKING

from nwcore.adapters.state.document_state import DocumentStateStore
from nwdes.shell.ports import Missing, Unreadable


if TYPE_CHECKING:
    from pathlib import Path


def _replace(_previous: object, record: bytes) -> bytes:
    return record


def _identity(value: object) -> object:
    return value


def document_store(path: Path) -> DocumentStateStore[object, bytes]:
    return DocumentStateStore(
        path,
        path,
        empty=None,
        fold=_replace,
        decode=_identity,
        encode=_identity,
        raw=True,
        missing=Missing,
        unreadable=Unreadable,
    )


def read_document(path: Path) -> bytes | Missing | Unreadable:
    """The document's bytes, or the Missing or Unreadable value the operating system's failure names."""
    return document_store(path).read()  # type: ignore[return-value]


def read_document_or_raise(path: Path) -> bytes:
    """The document's bytes; a missing or unreadable one raises the operating system's error for it."""
    found = read_document(path)
    if isinstance(found, Missing):
        raise FileNotFoundError(errno.ENOENT, os.strerror(errno.ENOENT), str(path))
    if isinstance(found, Unreadable):
        raise OSError(found.reason)
    return found


def store_document(path: Path, data: bytes) -> bytes:
    """Replace the whole document at path with data in one exclusive session; raises OSError on failure."""
    return document_store(path).apply(data)  # type: ignore[return-value]
