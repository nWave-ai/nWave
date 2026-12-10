"""The composition root of the entry point: the one module that builds the default adapters, each bound to its effect name.

A tool that needs another adapter for one name passes its own EffectPorts to nwcore.cli.entry.main instead, and nothing in nwcore
changes.
"""

from __future__ import annotations

from nwcore.adapters.file_lock import FileLock
from nwcore.adapters.file_reader import FileReader
from nwcore.adapters.git_adapter import GitAdapter
from nwcore.adapters.junit_parser import JunitParser
from nwcore.adapters.path_checker import PathChecker
from nwcore.adapters.process_runner import ProcessRunner
from nwcore.adapters.system_clock import SystemClock
from nwcore.adapters.workspace_writer import WorkspaceWriter
from nwcore.cli.effect_ports import EffectPorts


def default_effect_ports() -> EffectPorts:
    return EffectPorts(
        clock=SystemClock(),
        read_file=FileReader(),
        path_exists=PathChecker(),
        git=GitAdapter(),
        run_command=ProcessRunner(),
        parse_junit=JunitParser(),
        workspace_write=WorkspaceWriter(),
        lock=FileLock(),
    )
