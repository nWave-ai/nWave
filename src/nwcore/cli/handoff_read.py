"""The facts of a workspace (its handoff file) and the text of a file the entry point reads, each observed and read through the
ports and refused with the way to restore it when it cannot be read as the kind it must be."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.file_read import read_content, reason_of
from nwcore.cli.json_funnel import parse_json
from nwcore.cli.workspace_layout import HANDOFF, HANDOFF_WHY
from nwcore.cli.workspace_shape import kind_refusal, restore_how
from nwcore.handoff.facts import Facts
from nwcore.ports.file_unavailable import FileUnavailable
from nwcore.ports.path_exists_port import PathKind
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.cli.effect_ports import EffectPorts


def facts(folder: Path, rerun: str, ports: EffectPorts) -> Built[Facts] | Refused:
    path = folder / HANDOFF
    wrong = kind_refusal(path, "file", rerun, ports)
    if wrong is not None:
        return wrong
    if ports.path_exists.kind(str(path)) is not PathKind.FILE:
        return refuse(
            f"the handoff '{path}' is missing",
            HANDOFF_WHY,
            restore_how(path, rerun),
        )
    text = read_text(path, f"the handoff '{path}'", HANDOFF_WHY, rerun, ports)
    if isinstance(text, Refused):
        return text
    parsed = parse_json(text.value, f"the handoff '{path}'", HANDOFF_WHY, rerun, path)
    if isinstance(parsed, Refused):
        return parsed
    # The same text, parsed again without the hooks: the hooks only refuse what the funnel catches, so this cannot fail here.
    shaped = Facts.from_json(text.value)
    if isinstance(shaped, Refused):
        first = shaped.refusal.first
        return refuse(
            f"'{path}' is not a valid handoff: {first.what}",
            first.why,
            restore_how(path, rerun),
        )
    return shaped


def read_text(
    path: Path, subject: str, why: str, rerun: str, ports: EffectPorts
) -> Built[str] | Refused:
    """The text of a file the entry point reads through the read port: a file that cannot be read, or is not UTF-8, is refused
    with the way to restore it."""
    read = read_content(ports.read_file, path)
    if isinstance(read, FileUnavailable):
        return refuse(
            f"{subject} cannot be read: {reason_of(read, path)}",
            why,
            restore_how(path, rerun),
        )
    try:
        return Built(read.data.decode("utf-8"))
    except UnicodeDecodeError:
        return refuse(f"{subject} is not UTF-8 text", why, restore_how(path, rerun))
