"""The frozen candidate as a folder of its own: a red command runs there, and never in the project folder.

A command can change a tracked file, read it, and restore it before it exits, and git archive omits the files an attribute
marks export-ignore, so neither a before-and-after check nor an archive shows that a red ran on the frozen candidate. The folder
is therefore built and verified before the run:

- a commit identity is checked out as a detached worktree of the commit in a scratch folder (git applies no export-ignore to a
  worktree); the folder lists exactly the files of the commit's tree, and has no changes, or the snapshot is refused;
- a tree identity is rebuilt from exactly the files that define its digest (tracked and untracked, ignored files left out),
  copied byte for byte into an archive and extracted; the copy must hash to the identity, or the snapshot is refused.

The scratch folder is a child of the cache folder's frozen-candidates row (configuration/location table), and it is removed when
the run ends. A refusal carries WHAT, WHY and HOW.
"""

from __future__ import annotations

import io
import os
import tarfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from nwcore.domain.location.common_locations import COMMON_LOCATIONS
from nwcore.identity.identity import tree_digest
from nwcore.result.outcome import Refused
from nwexpress.domain.unreadable_candidate import Unreadable
from nwexpress.infrastructure.candidate_reader import (
    empty_folders,
    identity_listing,
    mode_of_kind,
    read_contents,
)
from nwexpress.infrastructure.commit_id import git_in


if TYPE_CHECKING:
    from nwcore.git.git_run import GitResult
    from nwexpress.domain.root_toplevel import Toplevel


GIT_TIMEOUT_S = 120


class SnapshotRefused(Exception):
    """The frozen candidate cannot be built as a folder the red may run in; the answer is refused with these words."""

    def __init__(self, what: str, why: str, how: str) -> None:
        super().__init__(what)
        self.what = what
        self.why = why
        self.how = how


@contextmanager
def frozen_folder(
    identity: str, root: Path, home: Path, toplevel: Toplevel | None = None
) -> Iterator[Path]:
    """The folder the red runs in, holding the frozen candidate, at the place root holds in the candidate. A tree identity
    reads the candidate's files from root, and a command that admitted root passes the top level it read (t-1142)."""
    if identity.startswith("commit:"):
        with _commit_folder(
            identity.removeprefix("commit:"), root, home, toplevel
        ) as folder:
            yield folder
        return
    if identity.startswith("tree:"):
        with _tree_folder(identity, root, home, toplevel) as folder:
            yield folder
        return
    raise SnapshotRefused(
        what=f"the candidate {identity} is neither a commit nor a tree digest",
        why="a red command runs only on a candidate that has a folder to be built from",
        how="packet the candidate again so it names a commit or a tree digest, then answer again",
    )


def _scratch(project_root: Path, home: Path) -> TemporaryDirectory[str]:
    """A scratch folder under the cache folder's frozen-candidates row, created when the row's folder is missing."""
    from nwcore.adapters.configuration.cache_folder_of import cache_folder_of

    resolved = cache_folder_of(project_root, home)
    if isinstance(resolved, Refused):
        defect = resolved.refusal.first
        raise SnapshotRefused(
            what=f"the cache folder cannot be resolved ({defect.what})",
            why="the frozen candidate is built in the cache folder's frozen-candidates row, which needs the cache folder",
            how=defect.how,
        )
    cache = resolved.value
    cache.joinpath(*COMMON_LOCATIONS.segments("cache.frozen_candidates")).mkdir(
        parents=True, exist_ok=True
    )
    return TemporaryDirectory(
        prefix="candidate-",
        dir=cache.joinpath(*COMMON_LOCATIONS.segments("cache.frozen_candidates")),
    )


@contextmanager
def _commit_folder(
    commit: str, root: Path, home: Path, toplevel: Toplevel | None = None
) -> Iterator[Path]:
    repository, prefix = _repository_and_prefix(root, toplevel)
    with _scratch(repository, home) as scratch:
        folder = Path(scratch) / "frozen"
        added = git_in(
            repository,
            "worktree",
            "add",
            "--detach",
            "--quiet",
            str(folder),
            commit,
            timeout=GIT_TIMEOUT_S,
        )
        if added.code != 0:
            raise SnapshotRefused(
                what=f"the frozen commit {commit} could not be checked out in a scratch folder ({_detail(added)})",
                why="a red command runs on the frozen candidate itself, and the checkout is how that candidate becomes a folder",
                how=f"check that git -C {repository} worktree add --detach <folder> {commit} succeeds, then answer again",
            )
        try:
            _verify_commit(folder, repository, commit)
            yield folder / prefix
        finally:
            git_in(
                repository,
                "worktree",
                "remove",
                "--force",
                str(folder),
                timeout=GIT_TIMEOUT_S,
            )


@contextmanager
def _tree_folder(
    identity: str, root: Path, home: Path, toplevel: Toplevel | None = None
) -> Iterator[Path]:
    listing = identity_listing(root, toplevel)
    if isinstance(listing, Unreadable):
        raise SnapshotRefused(
            what=f"the candidate files cannot be listed ({listing.reason})",
            why="a red command runs on the files that define the identity, and they cannot be read",
            how="make the project folder readable, then answer again",
        )
    base, files = listing
    if tree_digest(files).text != identity:
        raise SnapshotRefused(
            what=f"the files on disk no longer hash to {identity}, so the candidate changed",
            why="a red command runs only on the candidate the packet froze; a changed candidate is a new candidate",
            how="packet the changed candidate again, then answer about it",
        )
    for name, kind, _content in files:
        if kind in ("submodule", "unsupported"):
            raise SnapshotRefused(
                what=f"{name} is a {kind} entry, which the snapshot cannot reproduce",
                why="a red command runs on the candidate itself; a snapshot without the entry's real content would judge a different candidate",
                how="remove or commit the entry so the candidate holds only regular files, executables and symbolic links, then answer again",
            )
    empty = empty_folders(base)
    if empty:
        raise SnapshotRefused(
            what=f"the candidate holds empty folders git cannot record ({', '.join(empty[:5])})",
            why="git cannot hold an empty folder, so the identity cannot cover it and the snapshot cannot reproduce it",
            how="remove the empty folders from the project, then answer again",
        )
    with _scratch(root, home) as scratch:
        folder = Path(scratch) / "frozen"
        _extract(files, folder)
        replay = read_contents(folder, [name for name, _, _ in files])
        if isinstance(replay, Unreadable) or tree_digest(replay).text != identity:
            raise SnapshotRefused(
                what=f"the snapshot of {identity} does not hash to the identity",
                why="the red command would run on files other than the frozen candidate",
                how="answer again; if the snapshot keeps differing, the candidate has files that cannot be copied byte for byte",
            )
        yield folder / _relative_to(root, base)


def _extract(files: list[tuple[str, str, bytes | None]], folder: Path) -> None:
    """Extracts each entry with its kind into folder: a regular file, an executable, or a symbolic link. An entry the archive refuses is refused as a snapshot."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, kind, content in files:
            if content is None:
                continue
            member = tarfile.TarInfo(name)
            if kind == "symlink":
                member.type = tarfile.SYMTYPE
                member.linkname = os.fsdecode(content)
                archive.addfile(member)
                continue
            member.size = len(content)
            member.mode = mode_of_kind(kind) or 0o644
            archive.addfile(member, io.BytesIO(content))
    buffer.seek(0)
    try:
        with tarfile.open(fileobj=buffer, mode="r") as archive:
            archive.extractall(folder, filter="data")
        for name, kind, content in files:
            mode = mode_of_kind(kind)
            if content is not None and kind != "symlink" and mode is not None:
                (folder / name).chmod(mode)
    except (tarfile.TarError, OSError) as error:
        raise SnapshotRefused(
            what=f"the candidate holds an entry the snapshot cannot place ({error})",
            why="a symbolic link that leaves the candidate, or an entry that cannot be written, would make the red run on a different tree",
            how="remove the entry from the project, or make it refer inside the project, then answer again",
        ) from error


def _verify_commit(folder: Path, repository: Path, commit: str) -> None:
    expected = _tree_entries(
        git_in(repository, "ls-tree", "-r", "-z", commit, timeout=GIT_TIMEOUT_S),
        "ls-tree of " + commit,
        2,
    )
    actual = _tree_entries(
        git_in(folder, "ls-files", "-s", "-z", timeout=GIT_TIMEOUT_S),
        "the checkout's index",
        1,
    )
    if expected != actual:
        differing = sorted(
            expected.symmetric_difference(actual), key=lambda entry: entry[2]
        )
        names = ", ".join(path for _, _, path in differing[:5])
        raise SnapshotRefused(
            what=f"the checkout of {commit} does not list the files of the commit's tree (differs: {names})",
            why="a red command must run on every file of the frozen commit; a difference means the checkout is not the commit",
            how=f"check that git -C {repository} worktree add and ls-tree agree for {commit}, then answer again",
        )
    status = git_in(
        folder,
        "status",
        "--porcelain",
        "-z",
        "--untracked-files=all",
        "--ignored",
        timeout=GIT_TIMEOUT_S,
    )
    if status.code != 0 or status.stdout.strip():
        raise SnapshotRefused(
            what=f"the checkout of {commit} differs from the commit (git status is not clean)",
            why="a red command must run on the frozen commit exactly; a changed checkout is not that commit",
            how="answer again; the checkout is rebuilt from the commit each time",
        )


def _tree_entries(
    completed: GitResult[bytes], source: str, sha_at: int
) -> set[tuple[str, str, str]]:
    """(mode, object, path) of each record: ls-tree writes mode type object, ls-files writes mode object stage."""
    if completed.code != 0:
        raise SnapshotRefused(
            what=f"git could not list {source} ({_detail(completed)})",
            why="the snapshot is verified against the commit's tree, and that tree cannot be listed",
            how="check the repository with git status, then answer again",
        )
    entries: set[tuple[str, str, str]] = set()
    text = completed.stdout.decode("utf-8", errors="surrogateescape")
    for record in text.split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        fields = meta.split()
        entries.add((fields[0], fields[sha_at], path))
    return entries


def _repository_and_prefix(
    root: Path, toplevel: Toplevel | None = None
) -> tuple[Path, Path]:
    """The repository holding root and root's folder inside it. A command that admitted root passes the top level it read,
    so git is not asked for it again (t-1142); without it the top level is asked here."""
    if toplevel is None:
        top = git_in(root, "rev-parse", "--show-toplevel", timeout=GIT_TIMEOUT_S)
        repository = None if top.code != 0 else Path(top.stdout.decode().strip())
        top_detail = _detail(top)
    else:
        repository = None if toplevel.path is None else Path(toplevel.path)
        # The admitted read exited 0; base words a failing prefix read with the detail of its successful top-level read,
        # which is git's exit line when git printed nothing (t-1142 round 4: the same text as base).
        top_detail = (
            "git exited 0"
            if toplevel.path is not None
            else "the root is not inside a work tree"
        )
    prefix = git_in(root, "rev-parse", "--show-prefix", timeout=GIT_TIMEOUT_S)
    if repository is None or prefix.code != 0:
        raise SnapshotRefused(
            what=f"{root} is not inside a git repository ({top_detail})",
            why="a commit candidate is checked out from its repository",
            how="run the answer inside the project the packet froze",
        )
    return repository, Path(prefix.stdout.decode().strip() or ".")


def _relative_to(root: Path, base: Path) -> Path:
    return Path(os.path.relpath(root.resolve(), base.resolve()))


def _detail(completed: GitResult[bytes]) -> str:
    return (
        completed.stderr.decode(errors="replace").strip()
        or f"git exited {completed.code}"
    )
