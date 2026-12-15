"""One suite a project declares: its own command, the variables it may be given, and what a person must approve."""

import hashlib
import json
from dataclasses import dataclass

from nwcore.examine.declared_name import DECLARED_NAME
from nwcore.examine.suites.timeout import Timeout


@dataclass(frozen=True)
class DeclaredSuite:
    """One suite: a name, the argv of the project's own command, the names of the caller's variables it is
    forwarded, the text a person must approve (None when no approval is needed) and its timeout."""

    name: str
    argv: tuple[str, ...]
    forward: tuple[str, ...]
    approval: str | None
    timeout: Timeout

    def __post_init__(self) -> None:
        """A suite whose name is not a plain word cannot be built: its name becomes a file name in the scratch folder, so
        a name with a separator or a dot segment would write outside it. The declaration refuses such a name by name; a
        caller that skips that check is refused here."""
        if not isinstance(self.name, str) or not DECLARED_NAME.fullmatch(self.name):
            raise ValueError(
                f"WHAT: a suite was built with the name {self.name!r}. WHY: a suite name is one word of letters, digits, "
                "'-' or '_' that starts with a letter or digit, because it names a file in the scratch folder; any other "
                "name would write outside that folder. HOW: name the suite as the declaration names it, for example e2e."
            )

    @property
    def needs_approval(self) -> bool:
        return self.approval is not None

    @property
    def digest(self) -> str:
        """What an approval is bound to: the whole definition, so a changed command line needs a new approval."""
        canonical = json.dumps(
            [
                self.name,
                list(self.argv),
                list(self.forward),
                self.approval,
                self.timeout.seconds,
            ],
            separators=(",", ":"),
            ensure_ascii=True,
        )
        return hashlib.sha256(canonical.encode("ascii")).hexdigest()
