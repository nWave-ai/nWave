"""The text of a SHA-256 digest: 64 lower-case hexadecimal characters. Both digests of a lock entry are read through it."""

from __future__ import annotations

import re


_SHA256 = re.compile(r"[0-9a-f]{64}")


def is_sha256_hex(text: str) -> bool:
    return _SHA256.fullmatch(text) is not None
