"""Where the tests declaration of a project is read from.

Effects only: a file the caller names; else the repository's one tracked declaration,
``.nwave/tests-declaration.json``; else the ``tests`` block of the project's
``.nwave/config.json`` and, when the project has none, of the account's. The tiers
and the project root across git worktrees are ``NWaveConfig``'s; this module adds no
second reader of those files. Both the declaration and its ``temporary`` block are read
from the one document this module reads.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwave_ai.platform.config import NWaveConfig
from nwave_ai.testrun.declaration import (
    TRACKED,
    Declaration,
    Malformed,
    parse_declaration,
)
from nwave_ai.testrun.refusal import Refusal
from nwave_ai.testrun.temporary.temporary_declaration import (
    TemporaryDeclaration,
    parse_temporary,
)


if TYPE_CHECKING:
    from pathlib import Path


_WHY = "the queue and the selector act only on a declaration they understand in full"
_TEMPORARY_HOW = (
    "accepted keys of tests.temporary: placement ('ram' or 'disk'), "
    "ram_folder (an absolute folder on a RAM mount), min_free_mib (whole mebibytes)"
)
BUILT_IN = f"{TRACKED} (absent) and the tests block of .nwave/config.json (absent)"


@dataclass(frozen=True)
class Sourced:
    """A parsed declaration and the place it came from, for messages."""

    declaration: Declaration
    source: str


def _parsed(document: object | None, source: str) -> Sourced | Refusal:
    declaration = parse_declaration(document)
    if isinstance(declaration, Malformed):
        return Refusal(
            what=(
                f"the tests declaration in {source} is malformed: "
                f"{'; '.join(declaration.defects)}"
            ),
            why=_WHY,
            how="; ".join((f"correct these fields in {source}", *declaration.hints)),
        )
    return Sourced(declaration, source)


def _from_file(path: Path) -> tuple[object | None, str] | Refusal:
    """The document a named or tracked file holds, or the refusal that says why it cannot be read."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return Refusal(
            what=f"the tests declaration {path} cannot be read: {error}",
            why=_WHY,
            how=f"make {path} a JSON object with the tests declaration, or pass "
            "--declaration FILE naming one",
        )
    return document, str(path)


def _document(root: Path, named: Path | None) -> tuple[object | None, str] | Refusal:
    """The tests document that governs root and where it came from: the named file, else the tracked file, else the
    configuration tiers; the refusal of an unreadable one."""
    if named is not None:
        return _from_file(named)
    tracked = root / TRACKED
    if tracked.is_file():
        return _from_file(tracked)
    block = NWaveConfig(cwd=root).tests_declaration()
    if block.unreadable:
        unreadable = ", ".join(str(path) for path in block.unreadable)
        return Refusal(
            what=f"the configuration cannot be read as a JSON object: {unreadable}",
            why="an unreadable file may hold a tests declaration; guessing its content "
            "would run or select tests the project never declared",
            how=f"repair the JSON of {unreadable}, or pass --declaration FILE",
        )
    return block.value, str(block.source) if block.source else BUILT_IN


def load_declaration(root: Path, named: Path | None) -> Sourced | Refusal:
    """Read and parse the declaration that governs ``root``."""
    document = _document(root, named)
    if isinstance(document, Refusal):
        return document
    value, source = document
    return _parsed(value, source)


def load_temporary_declaration(
    root: Path, named: Path | None
) -> TemporaryDeclaration | Refusal:
    """The ``temporary`` block that governs ``root``: the built-in placement when the block is absent, else its values."""
    document = _document(root, named)
    if isinstance(document, Refusal):
        return document
    value, source = document
    block = value.get("temporary") if type(value) is dict else None
    declared, defects = parse_temporary(block)
    if defects:
        return Refusal(
            what=f"the tests declaration in {source} is malformed: {'; '.join(defects)}",
            why=_WHY,
            how="; ".join((f"correct these fields in {source}", _TEMPORARY_HOW)),
        )
    return declared
