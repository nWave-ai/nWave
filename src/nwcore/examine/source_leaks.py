"""The tokens of an expectation text that name repository source: a path, a snake_case symbol, a test id or a module (A30).

The examiner judges from the user's side and reads no source, so an expectation row, its text or its lacuna, names none
of these. One pure predicate, owned here: the refusal of `nwdes expectations row add` and the source-blindness law
(L-X1) both read it, so they cannot disagree. The core names no tool and no folder: the repository's package names are
passed in by the tool that owns the rows. A plain product or user word (a board, a hosting service, a package release,
a CamelCase product name) is not a source name and passes.

Recognised shapes: a slash path with a source-file suffix or at least three segments; a snake_case or UPPER_SNAKE
identifier with an underscore; a test_ name or "::"; a dotted package name from the given set. A two-segment slash word
with no source suffix (an "and/or" style word) passes by design; the rule accepts that gap rather than refuse ordinary
words. Returns the offending tokens in order, once each.
"""

from __future__ import annotations

import re
from functools import cache


_SUFFIX = (
    r"\.(?:py|pyi|tmpl|toml|json|md|ts|tsx|js|go|rs|java|cs|cpp|hpp|sh|yml|yaml)\b"
)
_PATH = re.compile(rf"\b[\w.\-]+(?:/[\w.\-]+)+\b|\b[\w\-]+{_SUFFIX}")
_SNAKE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")
_UPPER_SNAKE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")
_TEST_ID = re.compile(r"\btest_\w+|::")


@cache
def _module_pattern(packages: tuple[str, ...]) -> re.Pattern[str] | None:
    if not packages:
        return None
    alternatives = "|".join(re.escape(name) for name in sorted(packages))
    return re.compile(rf"\b(?:{alternatives})\.\w+")


def _is_path(token: str) -> bool:
    if "/" not in token:
        return True
    segments = token.split("/")
    return len(segments) >= 3 or bool(re.search(_SUFFIX, segments[-1]))


def source_leaks(text: str, packages: tuple[str, ...] = ()) -> tuple[str, ...]:
    """The tokens of `text` that name source, in the order they appear, each once; empty when none.

    `packages` are the repository's package names; a dotted name of one of them is a module of the source.
    """
    hits: list[tuple[int, str]] = []
    module = _module_pattern(tuple(packages))
    patterns = (_TEST_ID, _PATH, _SNAKE, _UPPER_SNAKE) + (
        (module,) if module is not None else ()
    )
    for pattern in patterns:
        for match in pattern.finditer(text):
            if pattern is _PATH and not _is_path(match.group(0)):
                continue
            hits.append((match.start(), match.group(0)))
    ordered = dict.fromkeys(token for _, token in sorted(hits))
    return tuple(ordered)
