"""What a candidate declares about its examination."""

from dataclasses import dataclass

from nwcore.examine.suites.declared_suite import DeclaredSuite
from nwcore.examine.workspace.declared_command import DeclaredCommand
from nwcore.examine.workspace.launch import Launch


@dataclass(frozen=True)
class Declaration:
    """What a candidate declares about its examination; required paths must be executables."""

    launch: Launch
    commands: tuple[DeclaredCommand, ...]
    package_parents: tuple[str, ...] | None = None
    required: tuple[str, ...] = ()
    build: str = ""
    suites: tuple[DeclaredSuite, ...] = ()
