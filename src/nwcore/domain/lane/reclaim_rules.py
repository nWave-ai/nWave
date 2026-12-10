"""The ignored paths a person can regenerate, so that losing them with the worktree loses nothing.

Values only. The data-file entries and the declared patterns are read by infrastructure and passed in.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from fnmatch import fnmatchcase
from typing import TYPE_CHECKING

from nwcore.domain.arguments.checks import (
    exact,
    exact_text,
    iterable_texts,
    refused_by_value,
)


if TYPE_CHECKING:
    from collections.abc import Iterable


@dataclass(frozen=True)
class RebuildableRules:
    """The ignored paths that a person can regenerate, so losing them with the worktree loses nothing.

    Three sources decide, and any one admitting a path is enough:

    * a data-file entry without a slash is a folder name: it admits a path with that whole name as a directory part,
      at any depth. The final part of a path is a file, so a file that merely carries the name is never admitted;
    * a data-file entry with a slash is a path prefix counted from the worktree root, compared whole parts, so it can
      name one file or one folder;
    * a declared pattern is an entry of lanes.disposable in the configuration. It is matched by the glob rule nwdes
      applies when it finalises a lane (src/nwcore/domain/lane/finalization.py), so one declaration serves both tools.
    """

    names: frozenset[str]
    prefixes: frozenset[tuple[str, ...]]
    patterns: tuple[str, ...] = ()

    @classmethod
    @refused_by_value
    def of(cls, entries: Iterable[str]) -> RebuildableRules:
        names: set[str] = set()
        prefixes: set[tuple[str, ...]] = set()
        for entry in iterable_texts(entries, "RebuildableRules.of", "entries"):
            parts = tuple(part for part in entry.split("/") if part)
            if not parts:
                continue
            if "/" in entry:
                prefixes.add(parts)
            else:
                names.add(entry)
        return cls(frozenset(names), frozenset(prefixes))

    @refused_by_value
    def with_patterns(self, patterns: Iterable[str]) -> RebuildableRules:
        rules = exact(self, RebuildableRules, "RebuildableRules.with_patterns", "self")
        return replace(
            rules,
            patterns=iterable_texts(
                patterns, "RebuildableRules.with_patterns", "patterns"
            ),
        )

    @refused_by_value
    def admits(self, path: str) -> bool:
        rules = exact(self, RebuildableRules, "RebuildableRules.admits", "self")
        checked = exact_text(path, "RebuildableRules.admits", "path")
        parts = tuple(part for part in checked.split("/") if part)
        if any(part in rules.names for part in parts[:-1]):
            return True
        if any(parts[: len(prefix)] == prefix for prefix in rules.prefixes):
            return True
        return any(
            fnmatchcase(checked, pattern + "*" if pattern.endswith("/") else pattern)
            for pattern in rules.patterns
        )
