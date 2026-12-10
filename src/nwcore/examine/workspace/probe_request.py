"""The request of one probe: the argv it was given, and the resolved path of each argument after the command name."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ProbeRequest:
    """The argv a probe was asked to run, and the resolved path of each argument after the command name."""

    argv: tuple[str, ...]
    resolved_arguments: tuple[str, ...]
