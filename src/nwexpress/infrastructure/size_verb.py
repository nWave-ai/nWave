"""The shell of `nwexpress work set`: it reads the declared size, asks the application for the size its words name and for the
line it prints, records the declaration, and declares the slices of the request it names."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.application.size_command import declaration_line, declared_size
from nwexpress.domain.size_declaration_words import declare_size
from nwexpress.infrastructure import slice_verb
from nwexpress.infrastructure.size_state import current_declaration, size_state


if TYPE_CHECKING:
    from nwcore.mode import Mode
    from nwexpress.infrastructure.cli import Cli
    from nwexpress.infrastructure.workspace import Workspace


def run_size(cli: Cli, arguments, workspace: Workspace, schema: Mode) -> int:
    size = declared_size(schema.sized, arguments.size, arguments.why, cli._how)
    store = size_state(workspace)
    current = current_declaration(store)
    declaration = declare_size(
        current,
        size,
        arguments.why,
        owner_note=arguments.owner_note,
        author=arguments.author,
    )
    if arguments.request:
        slice_verb.declare_for_size(arguments.request, size, workspace)
    if declaration is not current:
        store.apply(declaration)
    print(declaration_line(current, declaration, size))
    return 0
