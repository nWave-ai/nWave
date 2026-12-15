"""One declared public command."""

from dataclasses import dataclass, field

from nwcore.examine.suites.timeout import Timeout


@dataclass(frozen=True)
class DeclaredCommand:
    """One public command a declaration names, with what runs for it (MODULE:FUNCTION or a path) and how long a
    probe of it may run before it is ended."""

    name: str
    target: str
    timeout: Timeout = field(default_factory=lambda: Timeout(Timeout.COMMAND_DEFAULT))
