"""The kind and shape of a workspace before a verb reads or writes it: each entry the verb reads is the kind the entry point
reads it as, observed through the path-facts port; each write of the verb is admitted by nwcore's destination funnel before the
first write.

A refusal here is a Refused value with its WHAT, WHY and HOW; a call that a refusal stops has written nothing."""

from __future__ import annotations

import shlex
from typing import TYPE_CHECKING

from nwcore.cli.workspace_layout import ENTRIES, KIND_WHY, READS
from nwcore.paths.destination import destination
from nwcore.ports.path_exists_port import PathKind
from nwcore.result.checks import refuse
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from nwcore.cli.effect_ports import EffectPorts


def rerun_line(program: Sequence[str], verb: str, tokens: Sequence[str]) -> str:
    """The command line that runs this verb again with the same arguments, as the person typed them."""
    return shlex.join([*program, verb, *tokens])


def restore_how(path: Path, rerun: str) -> str:
    """The HOW of a damaged file: restore it from a copy kept beforehand, then run the same command again."""
    return f"restore {shlex.quote(str(path))} from a copy you keep, then run: {rerun}"


def kind_refusal(
    path: Path, kind: str, rerun: str, ports: EffectPorts
) -> Refused | None:
    """An entry that exists as the other kind than the entry point reads: the refusal names the path and the kind found, and
    its HOW moves the entry aside, restores the kind the entry point reads from a copy, then runs the command again. A missing
    entry, or a link to nothing, is not refused here; the caller reports it as missing."""
    found_kind = ports.path_exists.kind(str(path))
    wanted = PathKind.FOLDER if kind == "folder" else PathKind.FILE
    if found_kind in (PathKind.ABSENT, PathKind.LINK, wanted):
        return None
    found = {
        PathKind.FOLDER: "a folder",
        PathKind.FILE: "a file",
    }.get(found_kind, "neither a file nor a folder")
    wanted_text = "a folder" if kind == "folder" else "a file"
    moved = shlex.quote(str(path))
    aside = shlex.quote(f"{path}.aside")
    return refuse(
        f"'{path}' is {found}, but the second mode reads {wanted_text} there",
        KIND_WHY,
        f"move {moved} aside (mv -- {moved} {aside}), then restore {wanted_text} from a copy you keep, then run: {rerun}",
    )


def shape_check(
    folder: Path, verb: str, rerun: str, ports: EffectPorts
) -> Refused | None:
    """The kind of the workspace folder, then of each entry the verb reads (READS), checked before any read or write."""
    wrong = kind_refusal(folder, "folder", rerun, ports)
    if wrong is not None:
        return wrong
    for name in READS[verb]:
        relative, kind = ENTRIES[name]
        wrong = kind_refusal(folder / relative, kind, rerun, ports)
        if wrong is not None:
            return wrong
    return None


def admit_writes(
    folder: Path,
    files: tuple[str, ...],
    folders: tuple[str, ...],
    rerun: str,
    ports: EffectPorts,
) -> Refused | None:
    """Every write of a verb, checked through nwcore's funnel before the first one: the workspace folder itself, each folder the
    verb creates or enters, and each file it writes. The first refusal is returned; nothing has been written yet. Every
    component is observed through the path-facts port without following a link, so a fake port governs the admission."""
    observe = ports.path_exists.kind_no_follow
    root = destination(
        folder.parent, folder.name, rerun=rerun, leaf_folder=True, observe=observe
    )
    if isinstance(root, Refused):
        return root
    for relative in folders:
        checked = destination(
            folder, relative, rerun=rerun, leaf_folder=True, observe=observe
        )
        if isinstance(checked, Refused):
            return checked
    for relative in files:
        checked = destination(folder, relative, rerun=rerun, observe=observe)
        if isinstance(checked, Refused):
            return checked
    return None
