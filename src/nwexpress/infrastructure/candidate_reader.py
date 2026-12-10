"""Reads the identity of the candidate in a project directory.

Version control is an adapter here, not a requirement. When git answers and nothing is uncommitted, the identity
is the commit. When changes are uncommitted, or when no version control answers, the identity is a digest of the
tree state, and the returned notes say so: the caller prints them, so a weaker identity is never silent.

Nothing is left out of a reading. The run record (journal, review log, answers and the rest) lives in the private folder of
the lane, outside the worktree (ADR-CORE-003 Amendment 3, C1), so it is not in the candidate to begin with; the decision files
(REQUEST, the summary) are part of the candidate.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

from nwcore.git.git_run import GitNotRun, GitTimedOut, GitUnstarted
from nwcore.git.invoke import invoke
from nwcore.identity.identity import commit_identity, tree_digest
from nwcore.result.outcome import Built
from nwexpress.domain.observed_candidate import Observed
from nwexpress.domain.unreadable_candidate import Unreadable


GIT_TIMEOUT_S = 300
TWO_NAMES = frozenset("RC")


def read_candidate(root: Path) -> Observed | Unreadable:
    """The identity of the candidate in root."""
    if not root.is_dir():
        return Unreadable(f"the project directory {root} does not exist")
    arguments = ("-C", str(root), "rev-parse", "--show-toplevel")
    top = invoke(None, arguments, environment=None, timeout=GIT_TIMEOUT_S, stdin=b"")
    if isinstance(top, GitNotRun):
        return _unversioned(
            root, f"git cannot be run ({_not_run(top, ['git', *arguments])})"
        )
    if top.code != 0:
        return _unversioned(root, "it is not inside a git repository")
    return _versioned(Path(_text(top.stdout).strip()))


def _versioned(repository: Path) -> Observed | Unreadable:
    """The commit of a repository with nothing uncommitted, else a digest of the files git lists for it."""
    status = invoke(
        None,
        ("-C", str(repository), "status", "--porcelain", "-z", "--untracked-files=all"),
        environment=None,
        timeout=GIT_TIMEOUT_S,
        stdin=b"",
    )
    head = invoke(
        None,
        ("-C", str(repository), "rev-parse", "--verify", "--quiet", "HEAD^{commit}"),
        environment=None,
        timeout=GIT_TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(status, GitNotRun) or isinstance(head, GitNotRun) or status.code != 0:
        return Unreadable(f"git cannot read the state of {repository}")
    changed = _status_paths(_text(status.stdout))
    head_identity = commit_identity(_text(head.stdout)) if head.code == 0 else None
    identity = head_identity.value if isinstance(head_identity, Built) else None
    if identity is not None and not changed:
        return Observed(identity)
    # The listing below is the one identity_listing exposes to the red snapshot.
    files = _versioned_listing(repository)
    if isinstance(files, Unreadable):
        return files
    return Observed(
        tree_digest(files),
        (
            f"{repository} has uncommitted changes: the candidate identity is a digest of the tree state, not a "
            "commit. Commit the changes and run packet again to get a commit identity; a verdict for this digest "
            "does not carry over to that commit.",
        ),
    )


def _unversioned(root: Path, reason: str) -> Observed | Unreadable:
    """A digest of every file under the root, with the reason no version control names the candidate."""
    files = _unversioned_listing(root)
    if isinstance(files, Unreadable):
        return files
    return Observed(
        tree_digest(files),
        (
            f"no version control names the candidate in {root}: {reason}. The candidate identity is a digest of "
            "every file under that directory, so a build or cache file changes it too.",
        ),
    )


Entry = tuple[str, str, bytes | None]


def kind_of_mode(mode: int) -> str:
    """The identity kind of a regular file's permission bits: regular for 0644, executable for 0755, else the exact mode."""
    if mode == 0o644:
        return "regular"
    if mode == 0o755:
        return "executable"
    return f"mode-{mode:o}"


def mode_of_kind(kind: str) -> int | None:
    """The permission bits a regular file of the kind has, or None for a kind that is not a regular file."""
    if kind == "regular":
        return 0o644
    if kind == "executable":
        return 0o755
    if kind.startswith("mode-"):
        return int(kind.removeprefix("mode-"), 8)
    return None


def _versioned_listing(repository: Path) -> list[Entry] | Unreadable:
    """The entries git lists for a repository, each with its kind and its bytes."""
    listed = invoke(
        None,
        (
            "-C",
            str(repository),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
        ),
        environment=None,
        timeout=GIT_TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(listed, GitNotRun) or listed.code != 0:
        return Unreadable(f"git cannot list the files of {repository}")
    names = {name for name in _text(listed.stdout).split("\0") if name}
    staged = invoke(
        None,
        ("-C", str(repository), "ls-files", "-s", "-z", "--cached"),
        environment=None,
        timeout=GIT_TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(staged, GitNotRun) or staged.code != 0:
        return Unreadable(f"git cannot list the modes of {repository}")
    gitlinks = frozenset(
        record.partition("\t")[2]
        for record in _text(staged.stdout).split("\0")
        if record.startswith("160000 ")
    )
    return _contents(repository, sorted(names), gitlinks)


def _unversioned_listing(root: Path) -> list[Entry] | Unreadable:
    """Every entry under the root. A symbolic link is an entry of its own and is never followed."""
    names: list[str] = []
    for directory, subdirectories, filenames in os.walk(root):
        relative = os.path.relpath(directory, root)
        prefix = "" if relative == "." else relative + "/"
        linked = [
            name
            for name in subdirectories
            if os.path.islink(os.path.join(directory, name))
        ]
        names += [prefix + name for name in linked]
        subdirectories[:] = sorted(
            name for name in subdirectories if name not in linked
        )
        names += [prefix + name for name in filenames]
    return _contents(root, sorted(names), frozenset())


def identity_listing(root: Path) -> tuple[Path, list[Entry]] | Unreadable:
    """The folder the listed names are relative to, and the entries that define the tree digest of root.

    The red snapshot is built from exactly these entries, so a folder whose digest equals the identity is the candidate.
    """
    if not root.is_dir():
        return Unreadable(f"the project directory {root} does not exist")
    top = invoke(
        None,
        ("-C", str(root), "rev-parse", "--show-toplevel"),
        environment=None,
        timeout=GIT_TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(top, GitNotRun) or top.code != 0:
        files = _unversioned_listing(root)
        return files if isinstance(files, Unreadable) else (root, files)
    repository = Path(_text(top.stdout).strip())
    files = _versioned_listing(repository)
    return files if isinstance(files, Unreadable) else (repository, files)


def read_contents(base: Path, names: list[str]) -> list[Entry] | Unreadable:
    """The kind and bytes of each listed name under base, as the digest reads them."""
    return _contents(base, names, frozenset())


def empty_folders(base: Path) -> list[str]:
    """The folders under base that hold nothing. git cannot hold one, so the identity cannot cover it."""
    found: list[str] = []
    for directory, subdirectories, _filenames in os.walk(base):
        relative = os.path.relpath(directory, base)
        subdirectories[:] = sorted(name for name in subdirectories if name != ".git")
        if relative != "." and not os.listdir(directory):
            found.append(relative)
    return found


def _contents(
    base: Path, names: list[str], gitlinks: frozenset[str]
) -> list[Entry] | Unreadable:
    """Each listed path with its kind and bytes. A link is its target text, a submodule has no bytes, a gone path is absent."""
    entries: list[Entry] = []
    for name in names:
        path = base / name
        try:
            if name in gitlinks:
                entries.append((name, "submodule", None))
            elif path.is_symlink():
                entries.append((name, "symlink", os.fsencode(path.readlink())))
            elif path.is_file():
                kind = kind_of_mode(stat.S_IMODE(path.stat().st_mode))
                entries.append((name, kind, path.read_bytes()))
            elif path.exists():
                entries.append((name, "unsupported", None))
            else:
                entries.append((name, "regular", None))
        except OSError as error:
            return Unreadable(f"{path} cannot be read: {error.strerror or error}")
    return entries


def changed_paths(status: str) -> list[str]:
    """The uncommitted paths `git status --porcelain -z` names for a repository."""
    return _status_paths(status)


def _status_paths(status: str) -> list[str]:
    """Every path that `git status --porcelain -z` names.

    A renamed or copied file takes two fields: the new name after its two status letters, then the old name with
    no letters before it. The fields are read in order, so the old name is kept whole.
    """
    fields = iter(status.split("\0"))
    paths: list[str] = []
    for entry in fields:
        paths.append(entry[3:])
        if TWO_NAMES & set(entry[:2]):
            paths.append(next(fields, ""))
    return [path for path in paths if path]


def _text(data: bytes) -> str:
    return data.decode("utf-8", errors="surrogateescape")


def _not_run(run: GitUnstarted | GitTimedOut, argv: list[str]) -> str:
    """The reason a git call gave no answer, in the words the reader has always printed: the exception text of a timeout, else the system's error text."""
    if isinstance(run, GitTimedOut):
        return f"Command '{argv}' timed out after {run.seconds} seconds"
    return run.strerror or run.reason
