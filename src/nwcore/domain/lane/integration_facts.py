"""The facts an integration is judged on, read by the shell: whether the root repository was read, the trunk name and the trunk
tip, each with a flag that says whether it was read. An unread value is an empty text and is not judged."""

from dataclasses import dataclass


@dataclass(frozen=True)
class IntegrationFacts:
    repository_ok: bool
    trunk: str
    trunk_known: bool
    trunk_tip: str
    trunk_tip_known: bool
