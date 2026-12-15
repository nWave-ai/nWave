"""The error CommandLine.parse raises for a value a shell would act on; it carries the operator it found."""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.kinds.shell_operator import ShellOperator


class UnquotedOperator(ValueError):
    def __init__(self, operator: ShellOperator) -> None:
        super().__init__(operator.text)
        self.operator = operator
