"""The trunk guard as values: the hook script's bytes, the names of the guard file, and the classification of a hook
file already in place. No file is read or written here; the effects that find, read and install the guard live in
nwcore.adapters.lane.trunk_guard, and the refusals are the words of the caller.
"""

from __future__ import annotations

from nwcore.domain.arguments.checks import exact, exact_text, refused_by_value
from nwcore.domain.lane.guard_state import GuardState


GUARD_NAME = "reference-transaction"
# The file the guard is written to before it replaces the guard: its name, so a rollback can remove what a failed write left.
PARTIAL_NAME = GUARD_NAME + ".nwexpress-partial"
GUARD_MARKER = b"nwexpress trunk guard (reference-transaction)"
# The guard the predecessor tool wrote: its header line on line 2 and its last line. A file with both is that guard and
# is migrated to this one, not refused; any other file under the hook name is foreign and stays untouched.
PREDECESSOR_HEADER = b"# nwstep trunk guard (reference-transaction)"
PREDECESSOR_LAST_LINE = b"    raise SystemExit(main())"
DEFAULT_TRUNK = "master"

_TEMPLATE = '''#!__PYTHON__
# nwexpress trunk guard (reference-transaction)
#
# Guards against ACCIDENTS: an update of the trunk from a delivery worktree (a wrong branch -f, update-ref or push).
# It is NOT a wall. A process that sets core.hooksPath or skips hooks is not stopped by this file.
# The real recovery is the reflog of the trunk and the single-writer rule: the main checkout writes the trunk.
"""Refuses an update of the trunk made from a worktree other than the main checkout."""

import json
import subprocess
import sys
from pathlib import Path

DEFAULT_TRUNK = "__DEFAULT_TRUNK__"


def git(*arguments):
    completed = subprocess.run(
        ["git", *arguments], capture_output=True, text=True, check=False
    )
    return completed.returncode, completed.stdout.strip()


def configured_trunk(main):
    for path in (main / ".nwave" / "config.json", Path.home() / ".nwave" / "config.json"):
        if not path.is_file():
            continue
        try:
            document = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        lanes = document.get("lanes") if isinstance(document, dict) else None
        if isinstance(lanes, dict) and isinstance(lanes.get("trunk"), str):
            return lanes["trunk"]
    return DEFAULT_TRUNK


def main():
    if len(sys.argv) < 2 or sys.argv[1] != "prepared":
        return 0
    updates = [line.split() for line in sys.stdin if line.strip()]
    code, common = git("rev-parse", "--path-format=absolute", "--git-common-dir")
    code_top, top = git("rev-parse", "--show-toplevel")
    if code != 0 or code_top != 0 or not top:
        print("WHAT: the trunk update cannot be checked: git does not name the worktree", file=sys.stderr)
        print("WHY: the guard refuses what it cannot check", file=sys.stderr)
        print("HOW: run the update from the main checkout of the repository", file=sys.stderr)
        return 1
    try:
        main_checkout = Path(common).resolve().parent
        worktree = Path(top).resolve()
    except (OSError, RuntimeError) as error:
        print(f"WHAT: the trunk update is refused: the worktree or the main checkout cannot be resolved: {error}", file=sys.stderr)
        print("WHY: the guard refuses what it cannot check", file=sys.stderr)
        print("HOW: run the update from the main checkout of the repository, and check that no git location is a symbolic link loop", file=sys.stderr)
        return 1
    if worktree == main_checkout:
        return 0
    trunk = configured_trunk(main_checkout)
    if trunk is None:
        print("WHAT: the trunk update is refused: the configuration of the trunk cannot be read", file=sys.stderr)
        print("WHY: the guard needs lanes.trunk to know which ref is the trunk", file=sys.stderr)
        print("HOW: make the .nwave/config.json of the main checkout a readable JSON object, then retry", file=sys.stderr)
        return 1
    for _, _, ref in updates:
        if ref == "refs/heads/" + trunk:
            print(
                f"WHAT: the update of {ref} from the delivery worktree {top} is refused",
                file=sys.stderr,
            )
            print(
                "WHY: the trunk is written only by the main checkout "
                f"{main_checkout}; this guard stops ACCIDENTS (a wrong branch -f, update-ref or push). "
                "It does NOT stop a process that disables hooks (git -c core.hooksPath=... or a skipped hook): "
                "the real recovery is the reflog of the trunk and the single-writer rule",
                file=sys.stderr,
            )
            print(
                f"HOW: run the update from {main_checkout}, or cherry-pick the commit onto the trunk there; "
                "to bypass this guard on purpose, set core.hooksPath for that one command",
                file=sys.stderr,
            )
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''


@refused_by_value
def guard_content(python: str, trunk: str = DEFAULT_TRUNK) -> bytes:
    """The bytes of the guard hook for this interpreter; the default trunk is only the fallback the hook reads."""
    interpreter = exact_text(python, "guard_content", "python")
    default_trunk = exact_text(trunk, "guard_content", "trunk")
    return (
        _TEMPLATE.replace("__PYTHON__", interpreter)
        .replace("__DEFAULT_TRUNK__", default_trunk)
        .encode("utf-8")
    )


def _is_predecessor_guard(existing: bytes) -> bool:
    """True for the guard the predecessor tool wrote: its header on line 2 and its own last line."""
    lines = existing.splitlines()
    return (
        len(lines) > 2
        and lines[1] == PREDECESSOR_HEADER
        and lines[-1] == PREDECESSOR_LAST_LINE
    )


@refused_by_value
def classify_guard(existing: bytes | None, expected: bytes) -> GuardState:
    """Says whether the hook file in place is absent, nwexpress's and current, nwexpress's and stale, the predecessor
    tool's guard to migrate, or foreign. existing is None when no file is there."""
    wanted = exact(expected, bytes, "classify_guard", "expected")
    if existing is None:
        return GuardState.ABSENT
    found = exact(existing, bytes, "classify_guard", "existing")
    if GUARD_MARKER in found:
        return GuardState.CURRENT if found == wanted else GuardState.STALE
    if _is_predecessor_guard(found):
        return GuardState.PREDECESSOR
    return GuardState.FOREIGN
