"""The facts a delivery command reads about its checkouts, each asked once per command and held for that command.

The run identity owns one of these for its command. The top level, the link state, the common git directory and the private
folder of a checkout cannot be changed by a command, so they are asked once and held for the rest of that command
(t-1142, round 5; t-1158). An object holds the answers of one command only: a new command makes a new one, so no answer outlives
the run that read it.

The five checkout facts of one directory (top level, git directory, common directory, private folder) are read by one grouped
git call (t-1158): its answer serves each of those questions for that directory. When the grouped call does not exit 0 or
does not print one line per fact, each question is asked by its own reader, exactly as before, so every refusal keeps its text.
The private folder is named by the caller, which owns the name of the folder it keeps under a checkout.

HEAD and the checked-out branch are not held here at all. They are read by nwcore.adapters.head_read.read_head, which a command
calls once where it needs them and hands on as a value (t-1158, sentence 4).

It is an adapter: it reads git through the lane adapters, and no module outside the adapters starts a git process through it.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.adapters.lane import hook_git as git_hooks
from nwcore.adapters.lane import worktree_git
from nwcore.adapters.lane.git_call import call_git
from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.domain.lane.checkout_facts import CheckoutFacts
from nwcore.domain.lane.git_completed import GitCompleted
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.git_unavailable import GitUnavailable


def _grouped_questions(private_path: str) -> tuple[str, ...]:
    """The arguments of the one call that answers the five checkout facts, in the order CheckoutFacts reads its lines: the
    top level, the git directory, the common directory relative to the run directory, the private folder, and the common
    directory absolute."""
    return (
        "rev-parse",
        "--show-toplevel",
        "--git-dir",
        "--git-common-dir",
        "--git-path",
        private_path,
        "--path-format=absolute",
        "--git-common-dir",
    )


def _grouped(directory: Path, private_path: str) -> CheckoutFacts | None:
    """The five checkout facts of directory from one git call; None when that call does not exit 0, cannot run, or does not
    print one line per fact. The caller then asks each question on its own, which keeps its base answer and refusal."""
    try:
        completed = call_git(directory, _grouped_questions(private_path))
    except (GitUnavailable, GitHooksError):
        return None
    if not isinstance(completed, GitCompleted) or completed.returncode != 0:
        return None
    try:
        text = completed.stdout.decode("utf-8")
    except UnicodeDecodeError:
        return None
    return CheckoutFacts.parse(text.splitlines())


class CheckoutReads:
    """The facts one command holds about its checkouts; each is asked of git the first time only."""

    def __init__(self, private_path: str) -> None:
        self._private_path = private_path
        self._facts: dict[Path, CheckoutFacts | None] = {}
        self._toplevels: dict[Path, Path | None] = {}
        self._links: dict[Path, bool] = {}
        self._commons: dict[Path, Path | None] = {}

    def facts(self, directory: Path) -> CheckoutFacts | None:
        """The five checkout facts of directory, answered by one git call the first time and held for this command; None
        when that call does not answer, and each reader then asks git its own question."""
        if directory not in self._facts:
            self._facts[directory] = _grouped(directory, self._private_path)
        return self._facts[directory]

    def toplevel(self, root: Path) -> Path | None:
        """The top level of the work tree holding root, or None when root is not inside one. A failed read raises and holds
        no answer."""
        if root not in self._toplevels:
            facts = self.facts(root)
            self._toplevels[root] = (
                git_hooks.toplevel(root)
                if facts is None
                else resolve_location(Path(facts.top.strip()))
            )
        return self._toplevels[root]

    def linked(self, top: Path) -> bool:
        """True when top is a linked worktree. A failed read raises and holds no answer."""
        if top not in self._links:
            facts = self.facts(top)
            if facts is None:
                self._links[top] = git_hooks.is_linked_worktree(top)
            else:
                git_dir, common_dir = (
                    resolve_location(top / line)
                    for line in (facts.git_dir, facts.common_relative)
                )
                self._links[top] = git_dir != common_dir
        return self._links[top]

    def common(self, checkout: Path) -> Path | None:
        """The common git directory of the checkout, or None when git cannot tell."""
        if checkout not in self._commons:
            facts = self.facts(checkout)
            if facts is None:
                try:
                    self._commons[checkout] = worktree_git.common_directory(checkout)
                except GitHooksError:
                    self._commons[checkout] = None
            else:
                try:
                    location = resolve_location(Path(facts.common_absolute.strip()))
                except OSError:
                    location = None
                self._commons[checkout] = (
                    location if isinstance(location, Path) else None
                )
        return self._commons[checkout]

    def primary_checkout(self, checkout: Path) -> Path | None:
        """The primary checkout of the repository the checkout belongs to, or None when git cannot tell."""
        common = self.common(checkout)
        return None if common is None else common.parent
