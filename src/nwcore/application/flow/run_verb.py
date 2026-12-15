"""The verb runner: one call of a tool, decided as its steps in order. The runner is pure: it yields each step as a request value,
receives the answer the shell sends back, and returns the exit code of the call. It calls no port and performs no effect, so
the shell is the one place a call's effects run.

The order is the one a tool's command line has always followed. A special route answers first. Otherwise the call is parsed,
the early stage is tried, then the run is bound and the setup stage is tried, then the workspace is entered and the workspace
stage is tried, and a call no stage names falls back to the tool's journal text, printed as the call's output.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.flow.verb_request import (
    BindRequest,
    CallRequest,
    EnterRequest,
    FallbackRequest,
    InvokeRequest,
    ParseRequest,
    PrintRequest,
    RowsRequest,
    SpecialRequest,
)
from nwcore.domain.flow.verb_route import find_handler


if TYPE_CHECKING:
    from collections.abc import Generator, Sequence

    from nwcore.domain.flow.verb_request import VerbRequest


def run_verb(argv: Sequence[str]) -> Generator[VerbRequest, object, int]:
    words = tuple(argv)
    special = yield SpecialRequest(words)
    if special is not None:
        return (yield CallRequest(special))
    call = yield ParseRequest(words)
    early = find_handler(call.verb, (yield RowsRequest("early", None)))
    if early is not None:
        return (yield InvokeRequest(early, call.arguments))
    identity = yield BindRequest(call.arguments)
    setup = find_handler(call.verb, (yield RowsRequest("setup", identity)))
    if setup is not None:
        return (yield InvokeRequest(setup, call.arguments))
    state = yield EnterRequest(identity, call.arguments)
    route = find_handler(call.verb, (yield RowsRequest("workspace", state)))
    if route is not None:
        return (yield InvokeRequest(route, call.arguments))
    text = yield FallbackRequest(state)
    yield PrintRequest(text)
    return 0
