"""The verb route of a command-line shell: a table of rows, each naming the verbs it runs and the handler that runs them.

A tool states its table; the route chooses the handler of the first row that names the verb, or none. The work that precedes a
route (its defaults, its reads, its refusals of a missing workspace) stays with the tool, which runs it between the routes it
makes; the route does not run it. Nothing here names a verb.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from typing import Any


Handler = Callable[[Any], Any]
Row = tuple[frozenset[str], Handler]


def row(names: Iterable[str], handler: Handler) -> Row:
    """A row of a route: the verb names it runs, and the handler that runs them with the parsed arguments."""
    return frozenset(names), handler


def find_handler(verb: str | None, table: Sequence[Row]) -> Handler | None:
    """The handler of the first row that names the verb, or None when no row does."""
    for names, handler in table:
        if verb is not None and verb in names:
            return handler
    return None
