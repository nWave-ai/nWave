"""Exact text: a value whose exact type is str, and nothing else.

A str subclass is not text here: its own methods run when it is compared, hashed, formatted or measured. Admission reads
only the exact type of the value and calls no method of a value it refuses, nor of its metaclass.

Two construction paths share one check, rejection. ExactText.admit returns the TextRefusal of a rejected value; the
direct constructor raises ArgumentRefusedError for the same value, so a hostile value can never be held by an ExactText.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.arguments.argument_refused_error import ArgumentRefusedError
from nwcore.domain.arguments.checks import (
    exact,
    exact_snapshot,
    items_of,
    optional_exact,
    refused_by_value,
)
from nwcore.domain.arguments.type_name import type_name
from nwcore.text.text_refusal import TextRefusal


__all__ = [
    "ExactText",
    "exact",
    "exact_snapshot",
    "is_str_or_bytes",
    "items_of",
    "optional_exact",
    "refused_by_value",
    "rejection",
]

EXPECTED = "an exact str"


def rejection(value: object) -> TextRefusal | None:
    """The one exact-type rule of the lane: None when the exact type of value is str, else the refusal naming its type."""
    if type(value) is str:
        return None
    return TextRefusal(type_name(value))


def is_str_or_bytes(value: object) -> bool:
    """True for a str or bytes value of any subclass: a sequence of characters or bytes, never a collection of texts."""
    return isinstance(value, (str, bytes))


@dataclass(frozen=True)
class ExactText:
    """The text of a value whose exact type was checked. Build it with admit, or directly: both use rejection."""

    value: str

    def __post_init__(self) -> None:
        rejected = rejection(self.value)
        if rejected is not None:
            raise ArgumentRefusedError(
                ArgumentRefused("ExactText", "value", rejected.type_name, EXPECTED)
            )

    @classmethod
    def admit(cls, value: object) -> ExactText | TextRefusal:
        rejected = rejection(value)
        if rejected is not None:
            return rejected
        return cls(value)
