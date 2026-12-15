"""The scan that finds the first shell operator outside quotes in a command value, read the way a POSIX shell reads it."""

from __future__ import annotations

from nwcore.kinds.shell_operator import EXPANSION_OPERATORS, ShellOperator


CHAIN_OPERATORS = frozenset("&|;<>\n")
TWO_CHARACTER_OPERATORS = frozenset({"&&", "||", ">>", "<<"})


class OperatorScan:
    """Walks one value once, tracking whether the position is inside single or double quotes.

    Inside double quotes a backslash escapes only a double quote or a backslash, as shlex reads it, so an escaped
    dollar sign is still an expansion and is found. With expansions=False a dollar sign or backtick is ordinary text,
    which locates the first chain operator of a value whose expansions are read literally.
    """

    def __init__(self, raw: str, *, expansions: bool = True) -> None:
        self._raw = raw
        self._index = 0
        self._quote: str | None = None
        self._expansions = expansions

    def first(self) -> ShellOperator | None:
        while self._index < len(self._raw):
            found = self._visit()
            if found is not None:
                return found
            self._index += 1
        return None

    def _visit(self) -> ShellOperator | None:
        if self._quote == "'":
            self._close_single()
            return None
        if self._quote == '"':
            return self._inside_double()
        return self._outside()

    def _close_single(self) -> None:
        if self._char() == "'":
            self._quote = None

    def _inside_double(self) -> ShellOperator | None:
        if self._char() == "\\" and self._next() in ('"', "\\"):
            self._index += 1
            return None
        if self._char() == '"':
            self._quote = None
            return None
        if self._expands_here():
            return self._here(self._char())
        return None

    def _outside(self) -> ShellOperator | None:
        if self._char() == "\\":
            self._index += 1
            return None
        if self._char() in "'\"":
            self._quote = self._char()
            return None
        if self._pair() in TWO_CHARACTER_OPERATORS:
            return self._here(self._pair())
        if self._char() in CHAIN_OPERATORS:
            return self._here(self._char())
        if self._expands_here():
            return self._here(self._char())
        return None

    def _expands_here(self) -> bool:
        return self._expansions and self._char() in EXPANSION_OPERATORS

    def _char(self) -> str:
        return self._raw[self._index]

    def _next(self) -> str:
        return self._raw[self._index + 1 : self._index + 2]

    def _pair(self) -> str:
        return self._raw[self._index : self._index + 2]

    def _here(self, text: str) -> ShellOperator:
        return ShellOperator(text, self._index)
