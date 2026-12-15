"""Escaping of markdown punctuation: a backslash before each punctuation mark, and its reverse."""

from __future__ import annotations

import re
import string


_ESCAPED_PUNCTUATION = str.maketrans(
    {character: "\\" + character for character in string.punctuation}
)
_UNESCAPED_PUNCTUATION = re.compile(r"\\([" + re.escape(string.punctuation) + r"])")


def escaped(text: str) -> str:
    return text if text.isalnum() else text.translate(_ESCAPED_PUNCTUATION)


def unescape(text: str) -> str:
    return _UNESCAPED_PUNCTUATION.sub(r"\1", text) if "\\" in text else text
