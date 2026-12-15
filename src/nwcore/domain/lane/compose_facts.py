"""The facts a compose is judged on, read by the shell: whether the lane is open, whether the trunk tip was read, and whether the
ADR configuration was read. Each flag is decided by the shell before the check runs."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ComposeFacts:
    lane_ok: bool
    trunk_tip_ok: bool
    adr_ok: bool
