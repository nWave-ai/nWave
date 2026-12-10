"""Where the configuration files of one read are: the named root, the repository root, the home folder and the global file.

`ConfigurationLocations.of` is the one way a caller names a read. It keeps two roots by name. The repository tier is read
under the repository root: the main checkout when the root is a linked worktree, the root itself otherwise. The scope tier
(the feature or epic file) is read under the root the caller named, so a lane reads the feature file it holds and never
one that exists only in the main checkout. The home folder is used only when no global file is named; a caller that names
the global file passes it, and the reader never looks anywhere else for it.

Only the repository configuration resolves to the main checkout. Scope configuration is a tracked project file of the
checkout the caller named, so it is not resolved to the main checkout.

The repository root is read from the file system and starts no process: a `.git` folder is a checkout, a `.git` file
names the git directory of a linked worktree, and that directory's `commondir` file names the common directory the
checkout shares with its worktrees. The rule is the one `git rev-parse --git-common-dir` gives for these layouts, and a
process-free read is what lets a documents verb resolve its configuration without starting git.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.configuration.configuration_scope import ConfigurationScope


_GIT_ENTRY = ".git"
_GIT_DIRECTORY_LINE = "gitdir:"
_COMMON_DIRECTORY_FILE = "commondir"


def _repository_root(root: Path) -> Path:
    """The directory whose `.nwave/config.json` governs a project: the parent of the common git directory that a linked
    worktree shares with its main checkout. Outside git, or when the git entries cannot be read, the root itself is used."""
    try:
        if not root.is_dir():
            return root
        top = _work_tree_top(root.resolve())
        if top is None:
            return root
        git_entry = top / _GIT_ENTRY
        if git_entry.is_dir():
            return top
        git_directory = _linked_git_directory(git_entry)
        if git_directory is None:
            return root
        return _common_directory(git_directory).parent
    except (OSError, UnicodeDecodeError):
        return root


def _work_tree_top(start: Path) -> Path | None:
    """The nearest folder, start included, that holds a git entry; None when there is none.

    A project folder without a git entry of its own, inside a checkout, names that checkout: the walk does not stop at
    the first folder without `.git`. This is the rule git rev-parse --show-toplevel follows, and the nested case stops at
    the nearest checkout, not the outermost one."""
    for candidate in (start, *start.parents):
        if (candidate / _GIT_ENTRY).exists():
            return candidate
    return None


def _linked_git_directory(git_file: Path) -> Path | None:
    """The git directory a `.git` file names, when it names one that exists."""
    if not git_file.is_file():
        return None
    for line in git_file.read_text(encoding="utf-8").splitlines():
        if line.startswith(_GIT_DIRECTORY_LINE):
            directory = (
                git_file.parent / line[len(_GIT_DIRECTORY_LINE) :].strip()
            ).resolve()
            return directory if directory.is_dir() else None
    return None


def _common_directory(git_directory: Path) -> Path:
    """The directory a linked worktree's git directory shares with the checkout; the git directory itself otherwise."""
    common_file = git_directory / _COMMON_DIRECTORY_FILE
    if common_file.is_file():
        return (
            git_directory / common_file.read_text(encoding="utf-8").strip()
        ).resolve()
    return git_directory.resolve()


@dataclass(frozen=True)
class ConfigurationLocations:
    root: Path
    repository_root: Path
    home: Path | None = None
    scope: ConfigurationScope | None = None
    global_file: Path | None = None

    @classmethod
    def of(
        cls,
        root: Path,
        scope: ConfigurationScope | None = None,
        global_file: Path | None = None,
        home: Path | None = None,
    ) -> ConfigurationLocations:
        """The locations of a read named by root. The repository tier is read under the repository root (the main
        checkout for a linked worktree); the scope tier is read under root itself."""
        return cls(
            root=Path(root),
            repository_root=_repository_root(Path(root)),
            home=home,
            scope=scope,
            global_file=global_file,
        )
