"""What a project can run in its examination: the names of its public commands and its suites."""

from dataclasses import dataclass

from nwcore.examine.suites.declared_suite import DeclaredSuite


@dataclass(frozen=True)
class ProjectSetup:
    """The names of the commands a probe admits and the suites the project declares; both empty means nothing is runnable."""

    commands: tuple[str, ...] = ()
    suites: tuple[DeclaredSuite, ...] = ()

    @property
    def runs_nothing(self) -> bool:
        return not self.commands and not self.suites
