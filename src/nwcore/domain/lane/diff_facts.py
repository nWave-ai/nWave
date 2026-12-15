"""The facts of a change read from git's text output: names, name-status, line counts and the added lines of each file.

Pure: each function takes the text git printed and returns the fact. The git call that produced the text is the adapter's.
"""

from __future__ import annotations

import re

from nwcore.domain.arguments.checks import exact_text, refused_by_value


_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")


@refused_by_value
def nonblank_lines(text: str) -> list[str]:
    """Each line of the text, stripped, without the blank ones."""
    text = exact_text(text, "nonblank_lines", "text")
    return [line.strip() for line in text.splitlines() if line.strip()]


@refused_by_value
def name_status_of(text: str) -> list[tuple[str, str]]:
    """Each changed path with its status letter, in path order."""
    text = exact_text(text, "name_status_of", "text")
    entries: list[tuple[str, str]] = []
    for line in text.splitlines():
        status, _, path = line.partition("\t")
        if path:
            entries.append((status.strip(), path.strip()))
    return sorted(entries, key=lambda entry: entry[1])


@refused_by_value
def line_counts_of(text: str) -> dict[str, tuple[int | None, int | None]]:
    """Added and deleted lines per path; None for a binary file, which git does not count."""
    text = exact_text(text, "line_counts_of", "text")
    counts: dict[str, tuple[int | None, int | None]] = {}
    for line in text.splitlines():
        fields = line.split("\t", 2)
        if len(fields) != 3:
            continue
        added, deleted, path = fields
        counts[path] = (
            None if added == "-" else int(added),
            None if deleted == "-" else int(deleted),
        )
    return counts


@refused_by_value
def added_lines_of(text: str) -> dict[str, frozenset[int]]:
    """The added line numbers of each file a unified diff with no context lines names."""
    text = exact_text(text, "added_lines_of", "text")
    added: dict[str, set[int]] = {}
    current: str | None = None
    for line in text.splitlines():
        if line.startswith("+++ "):
            target = line[len("+++ ") :]
            current = None if target == "/dev/null" else target.removeprefix("b/")
            if current is not None:
                added.setdefault(current, set())
            continue
        match = _HUNK.match(line)
        if match is None or current is None:
            continue
        start = int(match.group(1))
        count = int(match.group(2)) if match.group(2) is not None else 1
        added[current].update(range(start, start + count))
    return {path: frozenset(lines) for path, lines in added.items()}
