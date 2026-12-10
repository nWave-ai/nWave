"""The refusal raised by a public function whose normal result is None, when an argument is hostile.

Raising is the only signal such a function can give: a returned refusal would be ignored by a caller that expects no value,
and the call would succeed silently. The exception carries the ArgumentRefused value and nothing else of the argument.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.domain.arguments.argument_refused import ArgumentRefused


class ArgumentRefusedError(Exception):
    """A hostile argument refused by a function whose normal result is None."""

    def __init__(self, refusal: ArgumentRefused) -> None:
        super().__init__(refusal.message)
        self.refusal = refusal
