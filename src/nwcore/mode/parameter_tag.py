"""The parameter tags of a template text: {{NAME|text}} declares a required short text, {{NAME|file}} a required reference
to an existing file. The tag is the one declaration of a parameter: its name is the command-line option, the handoff key
and the placeholder the template names.

Pure: the text is read by the composition root and passed in. Any other filter is a placeholder of the binder, not a
parameter, and is left to it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.mode.parameter_kind import ParameterKind


if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True)
class ParameterTag:
    name: str
    kind: ParameterKind

    def __post_init__(self) -> None:
        """A tag's name is the option, the handoff key and the placeholder name, so it is an identifier; its kind is a ParameterKind.
        Both are checked here, once, so a tag built by any caller holds valid parts (the text grammar checks them too)."""
        if not (isinstance(self.name, str) and _IDENTIFIER.fullmatch(self.name)):
            raise TypeError(
                f"a parameter tag's name is {self.name!r}: it must be an identifier"
            )
        if not isinstance(self.kind, ParameterKind):
            raise TypeError(
                f"the kind of tag {self.name!r} is {self.kind!r}: it must be a ParameterKind"
            )


_IDENTIFIER = re.compile(r"[A-Za-z_]\w*")
_TAG = re.compile(r"\{\{\s*([A-Za-z_]\w*)\s*\|\s*(text|file)\s*\}\}")


def parameter_tags(template_text: str) -> tuple[ParameterTag, ...]:
    """The parameter tags of the text, in the order they appear."""
    return tuple(
        ParameterTag(name, ParameterKind(kind))
        for name, kind in _TAG.findall(template_text)
    )


def replace_parameter_tags(
    template_text: str, contract: Callable[[str, ParameterKind], str | None]
) -> str:
    """The text with each parameter tag replaced by the text its contract gives it; a tag the contract declines (None)
    stays as written, so the binder refuses it with its own words."""

    def substitute(match: re.Match[str]) -> str:
        text = contract(match.group(1), ParameterKind(match.group(2)))
        return match.group(0) if text is None else text

    return _TAG.sub(substitute, template_text)
