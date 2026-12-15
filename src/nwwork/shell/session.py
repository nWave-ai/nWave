"""The context of one command: the main checkout, its configuration and the store the records live in.

The main checkout is the parent of the git common directory, so every worktree of the repository sees
the same store and the same configuration.
"""

from dataclasses import dataclass
from pathlib import Path

from nwcore.result.outcome import Built, Refused
from nwwork.domain.configuration import Configuration
from nwwork.shell import git
from nwwork.shell.work_configuration import read_work_configuration


@dataclass(frozen=True)
class Session:
    root: Path
    config: Configuration

    @property
    def store(self) -> Path:
        return self.root / self.config.store_directory


def open_session(cwd: Path, home: Path) -> Built[Session] | Refused:
    root = git.main_checkout(cwd)
    if isinstance(root, Refused):
        return root
    config = read_work_configuration(root.value, home)
    if isinstance(config, Refused):
        return config
    return Built(Session(root=root.value, config=config.value))
