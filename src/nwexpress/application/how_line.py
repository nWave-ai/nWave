"""Builds the exact nwexpress command lines a refusal tells the executor to run.

A run is named by --feature and --repo-root. The command line binds the run once it is resolved; every line built after that
names the bound run, so the lines name the same run the command used.
"""

from __future__ import annotations

import os
import shlex
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Sequence


class HowLine:
    def __init__(self, python: str | None = None) -> None:
        self._python = python or sys.executable
        self._feature: str | None = None
        self._root: Callable[[], Path] | None = None

    def bind_run(self, feature: str, root: Callable[[], Path]) -> None:
        """Names the run the command resolved: its feature, and the clone root its steps run in, read only when a line prints it."""
        self._feature = feature
        self._root = root

    def feature_args(self) -> tuple[str, ...]:
        """--feature with the bound feature; empty before a run is bound (a refusal raised before resolution)."""
        return () if self._feature is None else ("--feature", self._feature)

    def run_args(self) -> tuple[str, ...]:
        """--feature and --repo-root of the bound run; empty before a run is bound."""
        if self._root is None:
            return ()
        return (*self.feature_args(), "--repo-root", str(self._root()))

    def command(self, *args: str) -> str:
        return render_words((self._python, "-m", "nwexpress", *args))

    def remedy_command(self, *args: str) -> str:
        """One nwexpress command line of a remedy. Python is the runtime, so the interpreter path is the one this process
        runs under; every word is rendered by render_words for this platform, so the words reach the command unexpanded."""
        return render_words((self._python, "-m", "nwexpress", *args))

    def remedy_in(self, directory: str, *args: str) -> str:
        """One remedy command with the directory it runs in named as data: `in <directory>: <command>`. The directory is the
        working directory of that command, so a command that reads its working directory runs where the remedy says. A
        directory cmd.exe cannot keep literal gives the refusal alone, so no runnable command follows it."""
        if _refused_word((directory,)) is not None:
            return render_words((directory,))
        return f"in {render_words((directory,))}: {self.remedy_command(*args)}"


_CMD_REFUSED_CHARS = '%!"\n'


def render_words(words: Sequence[str]) -> str:
    """The words as one command line the platform's shell reads as those literal words. On Windows each word is wrapped in
    double quotes, which cmd.exe reads literally; a word holding a percent sign, an exclamation mark, a double quote or a
    newline cannot be kept literal there, so the line is a refusal naming that word. Elsewhere each word is single-quoted
    for a POSIX shell (shlex.quote), which expands nothing inside its quotes."""
    if os.name != "nt":
        return " ".join(shlex.quote(word) for word in words)
    refused = _refused_word(words)
    if refused is not None:
        return _refusal(refused)
    return " ".join(_cmd_quoted(word) for word in words)


def _refused_word(words: Sequence[str]) -> str | None:
    """The first word cmd.exe cannot keep literal, on Windows; None elsewhere or when every word can be kept."""
    if os.name != "nt":
        return None
    return next(
        (word for word in words if any(char in word for char in _CMD_REFUSED_CHARS)),
        None,
    )


def _cmd_quoted(word: str) -> str:
    """A word in double quotes. MSVCRT ends an argument at a quote preceded by an even run of backslashes, so the trailing
    run is doubled to keep the closing quote a quote."""
    trailing = len(word) - len(word.rstrip("\\"))
    return '"' + word + "\\" * trailing + '"'


def _refusal(word: str) -> str:
    return (
        f"cannot print this command for cmd.exe: the word {word!r} holds a double quote, a percent sign, an exclamation mark "
        "or a newline, which cmd.exe does not keep literal. Rename the path or name holding it so it has none of these, or "
        "run the steps from a POSIX shell."
    )
