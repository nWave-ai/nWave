"""The workspace's locks and writes, all through the ports: the handoff lock a record or a replay holds, the journal the engine
reads and appends through the read, path-facts, write and lock ports, and the handoff written as a temporary file renamed over it.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.journal.jsonl_journal import JsonlJournal
from nwcore.cli.workspace_layout import HANDOFF, HANDOFF_LOCK, JOURNAL, JOURNAL_LOCK
from nwcore.domain.journal.journal_files import JournalFiles
from nwcore.ports.journal.journal_io import JournalIO


if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from nwcore.cli.effect_ports import EffectPorts
    from nwcore.handoff.facts import Facts


def handoff_locked(folder: Path, ports: EffectPorts) -> AbstractContextManager[None]:
    """Hold the handoff lock while a record or a replay reads the facts, records, and writes the facts. The journal lock is
    taken inside it by the engine, always in this order."""
    return ports.lock.exclusive(str(folder / HANDOFF_LOCK))


def journal_port(folder: Path, ports: EffectPorts) -> JsonlJournal:
    """The journal of the workspace as the engine uses it: its reads, its append and its lock go through the verb's ports."""
    write = ports.workspace_write
    io = JournalIO(
        kind=ports.path_exists.kind,
        read=ports.read_file.read,
        append=lambda path, body, digest: write.append(
            str(folder), Path(path).name, body, digest
        ),
        lock=ports.lock,
    )
    return JsonlJournal(
        JournalFiles(journal=folder / JOURNAL, lock=folder / JOURNAL_LOCK),
        io=io,
    )


def write_facts(folder: Path, facts: Facts, ports: EffectPorts) -> None:
    ports.workspace_write.replace_plain(
        str(folder), HANDOFF, facts.to_json().encode("utf-8")
    )
