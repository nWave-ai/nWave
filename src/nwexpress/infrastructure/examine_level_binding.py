"""Binds the examine level of a run workspace: the first prompt records it, later prompts keep it.

The level a run states is fixed once. A later prompt whose configuration resolves another level
is refused, as a later prompt with another run mode is refused; a prompt that is refused writes
nothing. `bound_to` only reads, so it is safe before the mode is bound; `record` writes, and is
called after every other refusal has been ruled out. The refusals are the tables of
domain/examine_binding; this module reads and writes the file.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path

from nwcore.adapters.atomic_writes import write_atomic
from nwexpress.configuration.admission_vocabulary import (
    SCOPE_EXAMINE_BINDING,
    SCOPE_EXAMINE_LEVEL,
)
from nwexpress.domain import examine_level
from nwexpress.domain.examine_binding import level_changed_refusal, shape_refusal
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.admission_tables import precondition_table
from nwexpress.infrastructure.declared_tiers import catalog_examine


class ExamineLevelBinding:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> examine_level.Resolved | None:
        """The level this run is bound to, or None when no prompt has bound one yet (the port's read)."""
        return self.recorded()

    def recorded(self) -> examine_level.Resolved | None:
        """The level this workspace was bound to, or None when no prompt has bound one yet."""
        if not self._path.is_file():
            return None
        try:
            document = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise Refusal(
                refusal_id=RefusalId.INPUT_UNREADABLE,
                what=f"{self._path} cannot be read as JSON: {error}",
                why="the examine level of the run is read from this file; an unreadable file would let a prompt state another level",
                how=f"restore {self._path} or start a new run in a new workspace with nwexpress init",
            ) from None
        fields = document if isinstance(document, dict) else {}
        name = fields.get("level")
        source = fields.get("source")
        level = catalog_examine().named(name)
        refused = shape_refusal(
            self._path, level, source, precondition_table(SCOPE_EXAMINE_BINDING)
        )
        if refused is not None:
            raise refused
        return examine_level.Resolved(name, source, level)

    def bound_to(self, resolved: examine_level.Resolved) -> examine_level.Resolved:
        """The level the run states: the recorded one when bound, else the one resolved now. Writes nothing."""
        recorded = self.recorded()
        if recorded is None:
            return resolved
        refused = level_changed_refusal(
            recorded, resolved, precondition_table(SCOPE_EXAMINE_LEVEL)
        )
        if refused is not None:
            raise refused
        return recorded

    def apply(self, bound: examine_level.Resolved) -> examine_level.Resolved | None:
        """Writes the bound level once and returns the level bound afterwards; an already bound workspace keeps its file as it is.

        The file is published by the one atomic writer of nwcore, so a failure leaves neither a binding nor a temporary file. The
        mode is the one open(2) gave the file before (0o666, so the umask applies): the permission does not change.
        """
        if self.recorded() is not None:
            return self.recorded()
        payload = json.dumps({"level": bound.name, "source": bound.source}) + "\n"
        write_atomic(self._path, payload.encode("utf-8"), mode=0o666)
        return self.recorded()
