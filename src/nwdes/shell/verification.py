"""The declared verification commands of a slice, run through the nwcore run-commands adapter under the verification bound.

This module is the nwdes configuration of that adapter: it supplies the process runner and the bound. The shell calls
it; the rule and the split live in nwcore.adapters.run_commands.
"""

from nwcore.adapters.process_runner import ProcessRunner
from nwcore.adapters.run_commands import run_declared as run_commands


VERIFY_TIMEOUT_S = 120


def run_declared(commands, cwd) -> bool:
    return run_commands(
        commands, cwd, runner=ProcessRunner(), timeout_s=VERIFY_TIMEOUT_S
    )
