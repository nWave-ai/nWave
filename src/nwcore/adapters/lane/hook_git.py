"""Effects of the commit hook check: git reads of the work tree, the hook directory and core.hooksPath, and the declaring
config file. Every failure raises GitHooksError (GitUnavailable when git itself cannot run) with its reason; nothing is
returned as an empty fact. The pre-commit install is a process of its own and lives in nwcore.adapters.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.lane.git_call import call_git
from nwcore.adapters.lane.resolved_location import resolve_location
from nwcore.domain.arguments.checks import (
    exact_text,
    refused_by_value,
)
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.domain.lane.hook_state import HOOK_TYPES
from nwcore.domain.lane.source_hook import SourceHook, runnable


if TYPE_CHECKING:
    from nwcore.domain.lane.git_completed import GitCompleted


CONFIG_NAME = ".pre-commit-config.yaml"


@refused_by_value
def inside_work_tree(root: Path) -> bool:
    root = exact_path(root, "inside_work_tree", "root")
    completed = _git(root, "rev-parse", "--is-inside-work-tree")
    return completed.returncode == 0 and completed.stdout.strip() == b"true"


@refused_by_value
def declares_hooks(root: Path) -> bool:
    root = exact_path(root, "declares_hooks", "root")
    return (root / CONFIG_NAME).is_file()


@refused_by_value
def hooks_directory(root: Path) -> Path:
    root = exact_path(root, "hooks_directory", "root")
    completed = _git(root, "rev-parse", "--git-path", "hooks")
    _require(completed, f"the hook directory of {root} cannot be read")
    return resolve_location(root / completed.stdout.decode("utf-8").strip())


@refused_by_value
def hooks_path_value(root: Path) -> str | None:
    root = exact_path(root, "hooks_path_value", "root")
    completed = _git(root, "config", "--get", "core.hooksPath")
    if completed.returncode == 1:
        return None
    _require(completed, f"core.hooksPath of {root} cannot be read")
    return completed.stdout.decode("utf-8").strip()


@refused_by_value
def hook_file_contents(root: Path) -> tuple[bytes | None, ...]:
    root = exact_path(root, "hook_file_contents", "root")
    directory = hooks_directory(root)
    return tuple(_read_or_none(directory / name) for name in HOOK_TYPES)


@refused_by_value
def read_hooks(directory: Path) -> tuple[SourceHook, ...]:
    """Every regular file in directory with its permission bits and bytes; a directory that does not exist holds none."""
    directory = exact_path(directory, "read_hooks", "directory")
    if not directory.is_dir():
        return ()
    try:
        return tuple(
            SourceHook(
                name=path.name,
                mode=path.stat().st_mode & 0o7777,
                content=path.read_bytes(),
            )
            for path in sorted(directory.iterdir())
            if path.is_file()
        )
    except OSError as error:
        raise GitHooksError(
            f"the hook directory {directory} cannot be read: {error.strerror or error}"
        ) from None


@refused_by_value
def runnable_hooks(directory: Path) -> tuple[SourceHook, ...]:
    """The commit hooks in directory that git would run: executable, not a sample, and of a commit hook type.

    The trunk guard is a reference-transaction hook of nwexpress's own and is not a commit hook of the project.
    """
    directory = exact_path(directory, "runnable_hooks", "directory")
    return tuple(
        hook for hook in runnable(read_hooks(directory)) if hook.name in HOOK_TYPES
    )


def installer_available() -> bool:
    return importlib.util.find_spec("pre_commit") is not None


@refused_by_value
def hook_directory_contents(root: Path) -> dict[str, bytes]:
    """The bytes of every regular file in the hook directory of root, by name: the snapshot an install is measured by."""
    root = exact_path(root, "hook_directory_contents", "root")
    return {hook.name: hook.content for hook in read_hooks(hooks_directory(root))}


@refused_by_value
def worktree_count(root: Path) -> int:
    """How many worktrees the repository of root has, the primary checkout included."""
    root = exact_path(root, "worktree_count", "root")
    completed = _git(root, "worktree", "list", "--porcelain")
    _require(completed, f"the worktrees of {root} cannot be listed")
    return sum(
        1
        for line in completed.stdout.decode("utf-8").splitlines()
        if line.startswith("worktree ")
    )


@refused_by_value
def toplevel(root: Path) -> Path | None:
    """The resolved toplevel of the work tree holding root, or None when root is not inside one."""
    root = exact_path(root, "toplevel", "root")
    completed = _git(root, "rev-parse", "--show-toplevel")
    if completed.returncode != 0:
        return None
    return resolve_location(Path(completed.stdout.decode("utf-8").strip()))


@refused_by_value
def is_linked_worktree(top: Path) -> bool:
    """True when top is a linked worktree: its git directory is not the common directory the primary checkout uses."""
    top = exact_path(top, "is_linked_worktree", "top")
    completed = _git(top, "rev-parse", "--git-dir", "--git-common-dir")
    _require(completed, f"the git directories of {top} cannot be read")
    lines = completed.stdout.decode("utf-8").splitlines()
    if len(lines) != 2:
        raise GitHooksError(
            f"the git directories of {top} cannot be read: git printed {len(lines)} lines, expected 2"
        )
    git_dir, common_dir = (resolve_location(top / line) for line in lines)
    return git_dir != common_dir


@refused_by_value
def clone_marker(top: Path, key: str) -> str | None:
    """The delivery marker of top under key, written by the full-clone route of earlier deliveries; None when none is
    written."""
    top = exact_path(top, "clone_marker", "top")
    key = exact_text(key, "clone_marker", "key")
    completed = _git(top, "config", "--local", "--get", key)
    if completed.returncode == 1:
        return None
    _require(completed, f"the delivery marker of {top} cannot be read")
    return completed.stdout.decode("utf-8").strip()


def _git(root: Path, *args: str) -> GitCompleted:
    return call_git(root, args)


def _require(completed: GitCompleted, reason: str) -> None:
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise GitHooksError(f"{reason}: {detail or 'git exited without a message'}")


def _read_or_none(path: Path) -> bytes | None:
    if not path.is_file():
        return None
    return path.read_bytes()
