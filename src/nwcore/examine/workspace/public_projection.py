"""The committed public files of a candidate, with the declaration that runs them."""

from dataclasses import dataclass

from nwcore.examine.suites.declared_suite import DeclaredSuite
from nwcore.examine.workspace.declared_command import DeclaredCommand
from nwcore.examine.workspace.launch import Launch


@dataclass(frozen=True)
class PublicProjection:
    """The committed public files of a candidate, with the declaration that runs them."""

    files: tuple[tuple[str, bytes], ...]
    launch: Launch
    commands: tuple[DeclaredCommand, ...]
    package_parents: tuple[str, ...] | None
    build: str
    suites: tuple[DeclaredSuite, ...] = ()
