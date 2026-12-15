"""A process that was still running at its time limit and was ended, with the output it had written."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ProcessTimedOut:
    """What a process wrote before it was ended at its time limit."""

    stdout: bytes
    stderr: bytes
