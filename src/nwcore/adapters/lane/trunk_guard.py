"""The trunk guard: a reference-transaction hook, installed once in the hook directory every worktree shares.

It guards against ACCIDENTS: a wrong branch -f, update-ref or push made from a delivery worktree. It is NOT a wall: a
process that sets core.hooksPath or skips hooks is not stopped. The real recovery is the reflog of the trunk and the
single-writer rule. The hook's own refusal message says so, and the tests show the documented bypass working.

This module holds the effects: it finds, reads and installs the guard file. The bytes of the hook and the classification
of a file in place are values in nwcore.domain.lane.guard_script; the refusals are the words of the caller, which turns
GuardForeign and the OSError of a write into its own refusals.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.lane import hook_git
from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.arguments.path_check import exact_path
from nwcore.domain.lane.guard_foreign import GuardForeign
from nwcore.domain.lane.guard_outcome import GuardOutcome
from nwcore.domain.lane.guard_script import (
    GUARD_NAME,
    PARTIAL_NAME,
    classify_guard,
    guard_content,
)
from nwcore.domain.lane.guard_state import GuardState


if TYPE_CHECKING:
    from pathlib import Path


@refused_by_value
def guard_target(main: Path) -> Path:
    """The place of the guard in the hook directory of main. Raises GitHooksError when that directory cannot be read."""
    checked = exact_path(main, "guard_target", "main")
    return hook_git.hooks_directory(checked) / GUARD_NAME


@refused_by_value
def guard_state(target: Path, content: bytes) -> GuardState:
    """Reads the guard file, if any, and classifies it against the content the guard should have."""
    location = exact_path(target, "guard_state", "target")
    expected = exact(content, bytes, "guard_state", "content")
    existing = location.read_bytes() if location.exists() else None
    return classify_guard(existing, expected)


def check_guard(target: Path, python: str) -> None:
    """Refuses a foreign hook at target by raising GuardForeign. Writes nothing, so it can run before any write."""
    location = exact_path(target, "check_guard", "target")
    interpreter = exact_text(python, "check_guard", "python")
    if guard_state(location, guard_content(interpreter)) is GuardState.FOREIGN:
        raise GuardForeign(location)


@refused_by_value
def install_guard(target: Path, content: bytes) -> GuardOutcome:
    """Writes content to target, or raises GuardForeign when a hook of that name is neither nwexpress's nor the
    predecessor tool's guard. The predecessor guard is replaced by this one, so the trunk rule stays in force.

    The write is atomic: the content goes to a partial file that replaces the guard only when it is complete, and the
    partial file is removed when the write fails; the OSError of that write is raised to the caller.
    """
    location = exact_path(target, "install_guard", "target")
    payload = exact(content, bytes, "install_guard", "content")
    state = guard_state(location, payload)
    if state is GuardState.FOREIGN:
        raise GuardForeign(location)
    if state is GuardState.CURRENT:
        return GuardOutcome.CURRENT
    temporary = location.with_name(PARTIAL_NAME)
    try:
        temporary.write_bytes(payload)
        temporary.chmod(0o755)
        temporary.replace(location)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
    if state is GuardState.PREDECESSOR:
        return GuardOutcome.MIGRATED
    return GuardOutcome.INSTALLED
