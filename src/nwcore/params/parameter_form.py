"""The form a declared field is given in on the command line: one item of a repeated list, or one scalar value.

The form is one function of the field's kind: a kind that repeats is given as --item NAME=VALUE, every other kind as
--NAME VALUE. Usage, declaration and invocation all read the form from here; no other module reads the repetition of a
kind.
"""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.mode.field_kind import FieldKind


class ParameterForm(Enum):
    SCALAR = "scalar"
    ITEM = "item"

    @classmethod
    def of(cls, kind: FieldKind) -> ParameterForm:
        return cls.ITEM if kind.is_multi else cls.SCALAR

    @property
    def repeated(self) -> bool:
        return self is ParameterForm.ITEM

    def flag(self, name: str) -> str:
        """The option an example of the field starts with: the name in this form, the value still to come."""
        return f"--item {name}=" if self.repeated else f"--{name} "

    def give(self, name: str) -> str:
        """The text the usage line gives the field in: the option and the placeholder VALUE."""
        if self.repeated:
            return f"--item {name}=VALUE (repeat per entry)"
        return f"--{name} VALUE"

    def tokens(self, name: str, value: str) -> list[str]:
        """The command tokens that give the field this value."""
        if self.repeated:
            return ["--item", f"{name}={value}"]
        return [f"--{name}", value]
