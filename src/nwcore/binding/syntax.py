"""The placeholder syntax of a template, declared as data by the mode that owns the template."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True)
class Syntax:
    """The delimiters, the escapes, the filters, the absent text and the matching rule of a placeholder syntax.

    With `lenient` set, only a well-formed placeholder is a hole and any other text stays literal; otherwise a
    malformed delimiter is refused. `absent`, when set, is the text an empty value prints as.
    """

    opening: str
    closing: str
    escapes: bool
    filters: tuple[str, ...] = ()
    absent: str | None = None
    lenient: bool = False

    DOUBLE_BRACE: ClassVar[Syntax]
    SINGLE_BRACE: ClassVar[Syntax]
    PROMPT: ClassVar[Syntax]


# A placeholder is "{{name}}" or "{{name|csv}}"; a doubled delimiter has no meaning and is refused.
Syntax.DOUBLE_BRACE = Syntax("{{", "}}", escapes=False, filters=("csv",))
# A placeholder is "{name}"; "{{" and "}}" are literal braces, as str.format reads them.
Syntax.SINGLE_BRACE = Syntax("{", "}", escapes=True)
# The nwdes prompt: a placeholder is exactly "{{name}}", "{{name|bullets}}" or "{{name|csv}}"; any other text is
# literal, and an empty value prints "None.".
Syntax.PROMPT = Syntax(
    "{{",
    "}}",
    escapes=False,
    filters=("csv", "bullets"),
    absent="None.",
    lenient=True,
)
