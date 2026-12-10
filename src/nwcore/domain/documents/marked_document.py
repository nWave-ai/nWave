"""The document as it is stored: the marker line, then exactly the body. The marker says the engine's document writer wrote it."""

from __future__ import annotations


MARKER = b"<!-- nwcore-document: written by the engine document writer -->\n"


def marked_document(marker: bytes, body: bytes) -> bytes:
    return marker + body
