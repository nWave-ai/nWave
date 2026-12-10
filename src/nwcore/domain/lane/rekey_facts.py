"""The facts a rekey is judged on, read by the shell: whether the lane is open, the trunk tip was read, the ADR directory was
read, and whether the key flag names a valid ADR key (decided by the shell, which holds the ADR format)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RekeyFacts:
    lane_ok: bool
    trunk_tip_ok: bool
    adr_ok: bool
    key_valid: bool
