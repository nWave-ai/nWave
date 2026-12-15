"""The facts of the host a probe is planned against."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ProbeRuntime:
    """The facts of the host a probe is planned against: the candidate, its interpreter and its environment."""

    candidate: str
    executable: str
    has_source_directory: bool
    environment: Mapping[str, str]
