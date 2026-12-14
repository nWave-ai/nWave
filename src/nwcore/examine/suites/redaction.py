"""The values a suite was forwarded, masked out of everything the examination shows or keeps.

A forwarded value never appears in the output: every non-empty value is replaced in one pass, longest first, by a mask that holds
none of the values; and the result is checked once more against every value, because the text on both sides of a removed
value can join into another one. A stream that still holds a value after that is suppressed whole.
"""

import os
import re


MASK_CANDIDATES = (b"<forwarded>", b"<masked>", b"[masked]", b"#", b"*", b".")


def secrets_of(values):
    """The forwarded values to mask: every non-empty one, longest first, so that a value that contains another is masked whole.

    A short value is masked too, even where it mangles ordinary words of an output: a threshold would leave a short secret in
    the clear."""
    return tuple(
        sorted({value for value in values if value}, key=lambda value: -len(value))
    )


def secrets_of_suite(suite, environment):
    """The forwarded values of a suite, taken from the environment it is given: only the names the suite forwards."""
    return secrets_of(
        value for name, value in environment.items() if name in suite.forward
    )


def _bytes_of(secrets):
    """The bytes each value has in the environment: the platform encoding with surrogateescape, so that a value that holds
    bytes which are not text round-trips and never raises."""
    return tuple(
        sorted(
            {os.fsencode(secret) for secret in secrets if secret},
            key=lambda raw: -len(raw),
        )
    )


def mask_for(blobs):
    """The first mask that contains none of the values; the empty mask when every candidate holds one."""
    return next(
        (
            candidate
            for candidate in MASK_CANDIDATES
            if not any(blob in candidate for blob in blobs)
        ),
        b"",
    )


def redact(data: bytes, secrets) -> bytes:
    """The bytes with every occurrence of every value replaced in one pass; the empty bytes when a value could still be read in
    the result (the text around a mask can join into one)."""
    blobs = _bytes_of(secrets)
    if not blobs:
        return data
    mask = mask_for(blobs)
    masked = re.sub(
        b"|".join(re.escape(blob) for blob in blobs), lambda _found: mask, data
    )
    return b"" if any(blob in masked for blob in blobs) else masked
