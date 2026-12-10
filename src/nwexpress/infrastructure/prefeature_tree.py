"""Materialises a commit of the repository as a checkout for one step.

The tree of the revision (the base commit by default) is checked out, detached, into a folder the caller names: a clone of the
repository that shares its object store (git clone --shared --no-checkout, then git checkout --detach <commit>). So the folder
is a real checkout of that exact commit: git commands run in it see HEAD and the history, as they do in the working tree.
When the with-block ends normally (the step is recorded) the folder is removed. When the block is refused, the folder stays
until the next run of the same step replaces it, so the refusal can be inspected; the refusal message says so. When the block
is interrupted, or the checkout cannot be made, the folder is removed. An empty commit is checked out the same way, so its folder has a .git whose HEAD is that commit.
"""

from __future__ import annotations

import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.lane.git_diff_error import GitDiffError
from nwexpress.domain.candidate_file import CandidateFile
from nwexpress.domain.declared_path import DeclaredPath
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.baseline_store import change_of
from nwexpress.infrastructure.commit_id import commit_of, git_in


if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from nwcore.git.git_run import GitResult
    from nwexpress.domain.baseline import Baseline


# The limit of each git call of this module: a git transport limit, not a command bound.
_GIT_TIMEOUT_S = 300


def holds_every_name(tree: Path, relative: str, names: tuple[str, ...]) -> bool:
    """True when the file at relative in the tree holds every name as a whole word; a path that is not a file holds none."""
    path = tree / relative
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return all(re.search(rf"\b{re.escape(name)}\b", text) for name in names)


def production_changed(
    baseline: Baseline, declared: Iterable[str], generated: str
) -> bool:
    """True when the working tree changes a path that is neither a declared test file nor under the delivery's generated
    folder, or when the change cannot be read.

    generated is the repository-relative decision folder of this delivery (its location row: the nwexpress child of the
    feature folder, which holds the tool's own decision files). Nothing else is exempt: a code file under docs counts as code,
    and a document elsewhere counts too. The base copy of a declared test file runs only when this is False. An unreadable
    change answers True, so the overlay runs and the RED judge decides as before.
    """
    try:
        changed = change_of(baseline, working=True).names()
    except GitDiffError:
        return True
    if not isinstance(changed, frozenset):
        return True
    declared_paths = {DeclaredPath.parse(path).text for path in declared}
    prefix = f"{generated}/" if generated else None
    return any(
        path not in declared_paths and (prefix is None or not path.startswith(prefix))
        for path in changed
    )


@contextmanager
def materialized_tree(
    baseline: Baseline, target: Path, revision: str | None = None
) -> Iterator[Path]:
    """The tree of the revision (the base commit by default) in target, valid inside the with-block; see the module note for what remains on exit."""
    if baseline.top is None or baseline.sha is None:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the pre-feature tree cannot be read: {baseline.reason}",
            why="a RED or probe run needs the code as it was before the change, and no base commit is on record",
            how="initialize the workspace again from a revision that names a commit of the repository",
        )
    _remove(target)
    try:
        _unpack(baseline, target, revision)
    except BaseException:
        _remove(target)
        raise
    try:
        yield target
    except Refusal:
        raise
    except BaseException:
        _remove(target)
        raise
    _remove(target)


def _commit(baseline: Baseline, revision: str | None = None) -> str:
    """The revision (the recorded base when none is given) as the full id of a commit of the repository; a refusal when it
    names none (a value such as --output=PATH is never passed to git)."""
    try:
        return commit_of(Path(str(baseline.top)), str(revision or baseline.sha))
    except GitDiffError as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the base commit cannot be read: {error}",
            why="the pre-feature tree and the base checks are read from the recorded base commit, and git reads only a commit",
            how="record the base commit the workspace was initialized from, as git names it, then run the step again",
        ) from None


def tracked_paths(baseline: Baseline, revision: str | None = None) -> frozenset[str]:
    """The paths of a commit's tree (the base commit's by default), as git lists them; a refusal when git cannot list them."""
    sha = _commit(baseline, revision)
    listed = git_in(
        baseline.top, "ls-tree", "-r", "--name-only", sha, timeout=_GIT_TIMEOUT_S
    )
    if listed.code != 0:
        raise Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"git ls-tree of {sha} failed: {_detail(listed)}",
            why="the tree of the commit is read to find the files the record names, and git could not list it",
            how=f"check that git -C {baseline.top} ls-tree {sha} succeeds, then record the step again",
        )
    return frozenset(
        line for line in listed.stdout.decode("utf-8").splitlines() if line
    )


def file_at(baseline: Baseline, path: str, revision: str | None = None) -> str:
    """The text of path as a commit holds it (the base commit by default); a refusal when git cannot show it."""
    sha = _commit(baseline, revision)
    shown = git_in(baseline.top, "show", f"{sha}:{path}", timeout=_GIT_TIMEOUT_S)
    if shown.code != 0:
        raise Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"git show of {path} at {sha} failed: {_detail(shown)}",
            why="a test file is read from the commit to check what it defines, and git could not show it",
            how=f"check that git -C {baseline.top} show {sha}:{path} succeeds, then record the step again",
        )
    return shown.stdout.decode("utf-8", errors="replace")


def candidate_files_named(
    argv: list[str], candidate_root: Path, export: Path
) -> list[CandidateFile]:
    """The files of the candidate that the command's path arguments name under the candidate root, relative or absolute, each with
    whether the trunk-tip export holds the same file at the same place. An argument after the program that is not an option names a
    path when its part before '::' is an existing file of the candidate under the root; any other argument is not listed."""
    root = candidate_root.resolve()
    named_files: list[CandidateFile] = []
    for argument in argv[1:]:
        if argument.startswith("-"):
            continue
        path = argument.split("::", 1)[0]
        named = (root / path).resolve()
        if not named.is_file() or not named.is_relative_to(root):
            continue
        named_files.append(
            CandidateFile(path, (export / named.relative_to(root)).is_file())
        )
    return named_files


def _unpack(baseline: Baseline, target: Path, revision: str | None) -> None:
    sha = _commit(baseline, revision)
    # --template= copies no hook, and core.hooksPath set to the null device stops any hook the account or system configures:
    # a configured post-checkout hook would otherwise run during the checkout, and could write outside the export.
    cloned = git_in(
        baseline.top,
        "-c",
        f"core.hooksPath={os.devnull}",
        "clone",
        "--quiet",
        "--shared",
        "--no-checkout",
        "--template=",
        str(baseline.top),
        str(target),
        timeout=_GIT_TIMEOUT_S,
    )
    if cloned.code != 0:
        raise Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"git clone of {baseline.top} for {sha} failed: {_detail(cloned)}",
            why="the RED, probe and trunk-tip runs need a checkout of the commit, and git could not make one",
            how=f"check that git clone --shared {baseline.top} {target} succeeds, then run the step again",
        )
    checked = git_in(
        target,
        "-c",
        f"core.hooksPath={os.devnull}",
        "checkout",
        "--quiet",
        "--detach",
        sha,
        timeout=_GIT_TIMEOUT_S,
    )
    if checked.code != 0:
        raise Refusal(
            refusal_id=RefusalId.CHECK_FAILED,
            what=f"git checkout of {sha} in {target} failed: {_detail(checked)}",
            why="the RED, probe and trunk-tip runs need the checkout at the commit, and git could not detach it there",
            how=f"check that git -C {target} checkout --detach {sha} succeeds, then run the step again",
        )
    _drop_bytecode_caches(target)


def _drop_bytecode_caches(tree: Path) -> None:
    """Removes every __pycache__ folder of an export: bytecode is not source, and a run must not load a cache the commit happens
    to carry. Python accepts a cache whose recorded source time and size match the file, and a git export carries the commit
    time, so a stale cache can match the new source and make a run pass on old code."""
    for cache in [path for path in tree.rglob("__pycache__") if path.is_dir()]:
        shutil.rmtree(cache)


def _detail(completed: GitResult[bytes]) -> str:
    return completed.stderr.decode("utf-8", errors="replace").strip() or "no message"


def _remove(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    elif path.exists() or path.is_symlink():
        path.unlink()
