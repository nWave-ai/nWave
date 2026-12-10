"""The refusal of a value that is not exact text: it names the rejected value's type and never the value."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextRefusal:
    """type_name: the name of the rejected value's type, the only word of that value a refusal may use."""

    type_name: str
