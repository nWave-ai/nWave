"""The size declarations of a workspace behind the state store port: every declaration in order, the last one in force.

The strategy the workspace was created with decides where they live: the document strategy keeps them in size.json, the
journal strategy as records of the step state.size in size.jsonl, a journal of its own beside journal.jsonl. The run's journal
is not used for them: its last record decides a pending interactive pause, so a size record there would cancel the question.
Both files are guarded by the workspace lock. The decision that a declaration is admitted (the lowering rule) is the caller's,
made by nwcore's SizeDeclaration before anything is applied here.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from nwcore.adapters.state.document_state import DocumentStateStore
from nwcore.adapters.state.journal_state import JournalStateStore
from nwexpress.configuration.checks import JOURNAL
from nwexpress.infrastructure.run_journal import open_journal
from nwexpress.infrastructure.state_strategy import read_strategy


if TYPE_CHECKING:
    from nwcore.mode.size_declaration import SizeDeclaration
    from nwcore.ports.state_store_port import StateStorePort
    from nwexpress.infrastructure.workspace import Workspace


SIZE_STEP = "state.size"


def size_state(
    workspace: Workspace,
) -> StateStorePort[tuple[SizeDeclaration, ...], SizeDeclaration]:
    from nwcore.mode.size_declaration import SizeDeclaration

    if read_strategy(workspace) == JOURNAL:
        return JournalStateStore(
            open_journal(workspace.size_journal_path, workspace.lock_path),
            step=SIZE_STEP,
            empty=(),
            fold=_declare,
            decode_record=SizeDeclaration.from_dict,
            encode_record=SizeDeclaration.to_dict,
            clock=_clock,
        )
    return DocumentStateStore(
        workspace.size_path,
        workspace.lock_path,
        empty=(),
        fold=_declare,
        decode=lambda document: tuple(
            SizeDeclaration.from_dict(item) for item in document["declarations"]
        ),
        encode=lambda declarations: {
            "declarations": [item.to_dict() for item in declarations]
        },
    )


def current_declaration(store: StateStorePort) -> SizeDeclaration | None:
    """The declaration in force, or None when no size has been declared."""
    declarations = store.read()
    return declarations[-1] if declarations else None


def _declare(
    declarations: tuple[SizeDeclaration, ...], declaration: SizeDeclaration
) -> tuple[SizeDeclaration, ...]:
    return (*declarations, declaration)


def _clock() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
