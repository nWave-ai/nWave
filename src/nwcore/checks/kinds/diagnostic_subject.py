"""The text a Finding or a refusal uses to name a received value: total for every Python object.

Forming a Finding must never raise, so the value is shown by its repr when that works and by its type name when it does
not: a repr can raise ValueError (an integer beyond the interpreter's digit limit), RecursionError, or anything a user
__repr__ raises, and a repr can be empty or blank, which a Finding refuses. The text is cut to a fixed length, so a
hostile value cannot make a Finding arbitrarily large.
"""

from __future__ import annotations


MAXIMUM_LENGTH = 80
ELLIPSIS = "..."
UNPRINTABLE = "<unprintable object>"


def diagnostic_subject(value: object) -> str:
    try:
        text: object = repr(value)
    except Exception:
        text = None
    if type(text) is not str or not text.strip():
        try:
            text = f"<{type(value).__name__} object>"
        except Exception:
            text = UNPRINTABLE
    if len(text) > MAXIMUM_LENGTH:
        text = text[: MAXIMUM_LENGTH - len(ELLIPSIS)] + ELLIPSIS
    return text
