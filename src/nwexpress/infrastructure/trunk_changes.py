"""The git reads of a trunk that moved after the base commit.

Every revision a read takes is resolved to a commit first (commit_id.commit_of), and a path comes after `--`. The reads give:
the files the trunk changed since the base, the files the lane changed since the merge base with the trunk (the slice's own
changes, conflict resolutions included, since they change the lane's tree), whether the lane composed the trunk, the trunk
commit that last changed a file, and the test ids a commit left in the folder of a removed test file. The decisions are made in
domain.trunk_split and domain.trunk_change.
"""

from __future__ import annotations

import re
from pathlib import Path

from nwcore.adapters.lane.git_call import TIMEOUT_S as _TIMEOUT_SECONDS
from nwcore.domain.lane.git_diff_error import GitDiffError
from nwexpress.domain.trunk_split import module_of
from nwexpress.infrastructure.commit_id import commit_of, git_text


_TEST_DEFINITION = re.compile(r"^\s*def (test_\w+)\(", re.MULTILINE)


def changed_files(top: Path, base: str, tip: str) -> frozenset[str]:
    """The paths whose content differs between base and tip, as trees."""
    return frozenset(
        line
        for line in git_text(
            top,
            "diff",
            "--name-only",
            commit_of(top, base),
            commit_of(top, tip),
            "--",
            timeout=_TIMEOUT_SECONDS,
        ).splitlines()
        if line
    )


def merge_base(top: Path, left: str, right: str) -> str:
    """The best common ancestor of left and right: the trunk commit the lane composed, or the base when it composed none."""
    return git_text(
        top,
        "merge-base",
        commit_of(top, left),
        commit_of(top, right),
        timeout=_TIMEOUT_SECONDS,
    ).strip()


def composed(top: Path, base: str, tip: str) -> bool:
    """True when the lane's history holds a commit the trunk added after the base, that is, the lane composed the trunk."""
    base_id = commit_of(top, base)
    tip_id = commit_of(top, tip)
    added = set(
        git_text(
            top, "rev-list", f"{base_id}..{tip_id}", "--", timeout=_TIMEOUT_SECONDS
        ).split()
    )
    held = set(
        git_text(
            top, "rev-list", f"{base_id}..HEAD", "--", timeout=_TIMEOUT_SECONDS
        ).split()
    )
    return bool(added & held)


def last_change(top: Path, base: str, tip: str, path: str) -> str | None:
    """The newest commit between base and tip that changed path, or None when no commit did."""
    commit = git_text(
        top,
        "log",
        "-1",
        "--format=%H",
        f"{commit_of(top, base)}..{commit_of(top, tip)}",
        "--",
        path,
        timeout=_TIMEOUT_SECONDS,
    ).strip()
    return commit or None


def subject(top: Path, commit: str) -> str:
    return git_text(
        top,
        "log",
        "-1",
        "--format=%s",
        commit_of(top, commit),
        timeout=_TIMEOUT_SECONDS,
    ).strip()


def replacements(top: Path, commit: str, path: str) -> tuple[str, ...]:
    """The test ids a commit left in the folder of path: each test function of each test module it changed there.

    A suggestion only. A module the commit deleted holds no test on the commit and contributes nothing.
    """
    commit_id = commit_of(top, commit)
    folder = Path(path).parent.as_posix()
    suffix = Path(path).suffix
    ids: list[str] = []
    for name in git_text(
        top,
        "diff-tree",
        "--no-commit-id",
        "--name-only",
        "-r",
        "--root",
        commit_id,
        "--",
        timeout=_TIMEOUT_SECONDS,
    ).splitlines():
        if Path(name).suffix != suffix or Path(name).parent.as_posix() != folder:
            continue
        try:
            text = git_text(
                top, "show", f"{commit_id}:{name}", timeout=_TIMEOUT_SECONDS
            )
        except GitDiffError:
            continue
        module = module_of(name)
        ids.extend(f"{module}::{found}" for found in _TEST_DEFINITION.findall(text))
    return tuple(dict.fromkeys(ids))
