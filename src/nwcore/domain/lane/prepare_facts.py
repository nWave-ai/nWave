"""The facts a lane verb is admitted on, decided by the shell before the admission runs: the source the configuration refusals
name, the name of the repository root flag as the shell parses it, whether the feature id is valid and the ADR key of a rekey
is valid (both decided by the shell, which holds the handoff and ADR formats), and the feature's previous handoff: whether it
was inspected and the defects of that inspection."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PrepareFacts:
    config_label: str
    root_flag: str
    feature_valid: bool
    key_valid: bool
    inspected: bool
    inspection_defects: tuple
