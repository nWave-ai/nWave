"""The effect names a tool's entry point takes, one value each: the clock, the read-file, path-facts, git, run-command, parse-junit,
workspace-write and lock ports.

The first seven are named as nwcore.checks.ports.Ports names them. The lock is the eighth: a verb takes the workspace lock
through it, so a run of the verbs needs no real lock file, and the default lock adapter is the one place fcntl is used by the
entry point. A caller passes a value to nwcore.cli.entry.main to replace any default adapter. All eight are required.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from nwcore.ports.clock_port import ClockPort
    from nwcore.ports.git_port import GitPort
    from nwcore.ports.lock_port import LockPort
    from nwcore.ports.parse_junit_port import ParseJunitPort
    from nwcore.ports.path_exists_port import PathExistsPort
    from nwcore.ports.read_file_port import ReadFilePort
    from nwcore.ports.run_command_port import RunCommandPort
    from nwcore.ports.workspace_write_port import WorkspaceWritePort


@dataclass(frozen=True)
class EffectPorts:
    clock: ClockPort
    read_file: ReadFilePort
    path_exists: PathExistsPort
    git: GitPort
    run_command: RunCommandPort
    parse_junit: ParseJunitPort
    workspace_write: WorkspaceWritePort
    lock: LockPort
