"""The requests a verb call makes of its tool, as values: the verb runner yields one at each step and the shell performs it and
sends back the answer. The variants are one sum type, so they stay in this one file.

A request names what is needed and holds the facts it needs; it does no effect. The answer of each is what the shell returns:
the parsed call, the special route, the run identity, the route rows of a stage, the workspace state, the fallback text, or the
exit code of a handler. A request that prints, invokes a handler or runs a thunk is performed by the shell, which owns the
streams.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable


@dataclass(frozen=True)
class ParseRequest:
    argv: tuple[str, ...]


@dataclass(frozen=True)
class SpecialRequest:
    argv: tuple[str, ...]


@dataclass(frozen=True)
class BindRequest:
    arguments: object


@dataclass(frozen=True)
class RowsRequest:
    stage: str
    context: object


@dataclass(frozen=True)
class EnterRequest:
    identity: object
    arguments: object


@dataclass(frozen=True)
class FallbackRequest:
    state: object


@dataclass(frozen=True)
class InvokeRequest:
    handler: Callable[[object], int]
    arguments: object


@dataclass(frozen=True)
class CallRequest:
    thunk: Callable[[], int]


@dataclass(frozen=True)
class PrintRequest:
    text: str
