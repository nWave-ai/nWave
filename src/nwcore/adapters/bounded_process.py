"""The effect that starts one process without a shell and waits at most its time limit.

Output goes to temporary files, not pipes: a child of the command that keeps running and holds a pipe open would otherwise
keep the reader waiting after the command itself was ended. Nothing is started in the background: at the limit the process is
ended and its output so far is returned.

Two starts, one for each caller. A probe of a declared command starts through subprocess.run, the operating-system start port
the descriptor-launch tests act on, and at its limit the command's own process is ended; a process that command started may
outlive it. A suite starts through subprocess.Popen in its own session (POSIX) or process group (Windows), and at its limit its
process group and every descendant still linked to it by parent are ended. The group and each descendant found are first stopped
(SIGSTOP), so that none can start another while the tree is read, and then killed by pid. The descendants are read from /proc where it
exists and from ps elsewhere (macOS), so a child that left the group (setsid) is ended too. A process that detached itself and was re-parented to
init before the limit (a daemon) is not found: no portable method finds it without a control group or a job object.
"""

from __future__ import annotations

import os
import signal
import subprocess
import tempfile
from contextlib import suppress
from pathlib import Path
from typing import IO, TYPE_CHECKING

from nwcore.adapters.process_timed_out import ProcessTimedOut


if TYPE_CHECKING:
    from nwcore.adapters.bounded_start import BoundedStart


GRACE_SECONDS = 10
FREEZE_ROUNDS = 6


def parse_process_table(text: str) -> dict[int, list[int]]:
    """The children of each process from lines of `pid ppid`; a line that is not two whole numbers is ignored."""
    children: dict[int, list[int]] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 2 and all(field.isdigit() for field in fields):
            children.setdefault(int(fields[1]), []).append(int(fields[0]))
    return children


def _table_from_proc() -> dict[int, list[int]] | None:
    """The children of each process read from /proc, or None where /proc does not exist."""
    proc = Path("/proc")
    if not proc.is_dir():
        return None
    rows = []
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            raw = (entry / "stat").read_bytes()
            rows.append(f"{entry.name} {int(raw[raw.rindex(b')') + 2 :].split()[1])}")
        except (OSError, ValueError, IndexError):
            continue
    return parse_process_table("\n".join(rows))


def table_from_ps() -> dict[int, list[int]]:
    """The children of each process as ps lists them (macOS and other systems without /proc); empty when ps cannot run."""
    try:
        done = subprocess.run(
            ["ps", "-A", "-o", "pid=,ppid="],
            capture_output=True,
            text=True,
            check=False,
            timeout=GRACE_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_process_table(done.stdout)


def _parents_by_process() -> dict[int, list[int]]:
    """The children of each process: from /proc where it exists, else from ps."""
    from_proc = _table_from_proc()
    return table_from_ps() if from_proc is None else from_proc


def descendants_of(pid: int) -> tuple[int, ...]:
    """Every process below pid by parent, as the system shows them now."""
    children = _parents_by_process()
    found: list[int] = []
    pending = [pid]
    while pending:
        for child in children.get(pending.pop(), ()):
            found.append(child)
            pending.append(child)
    return tuple(found)


def _signal(pid: int, signum: int) -> None:
    with suppress(ProcessLookupError, PermissionError):
        os.kill(pid, signum)


def _freeze_and_collect(process: subprocess.Popen) -> set[int]:
    """Stop the suite's group and then each descendant found, until no new one appears, so that none can start another
    while the tree is being read. A process that is stopped cannot fork; the rounds are bounded. Only POSIX has the group
    stop; on Windows the tree is ended by taskkill and nothing is frozen."""
    known: set[int] = set()
    if os.name != "nt":
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGSTOP)
        for _round in range(FREEZE_ROUNDS):
            new = set(descendants_of(process.pid)) - known
            if not new:
                break
            for pid in new:
                _signal(pid, signal.SIGSTOP)
            known |= new
    return known


def _end_tree(process: subprocess.Popen) -> None:
    if os.name == "nt":
        with suppress(subprocess.TimeoutExpired, OSError):
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(process.pid)],
                capture_output=True,
                check=False,
                timeout=GRACE_SECONDS,
            )
        with suppress(OSError):
            process.kill()
    else:
        below = _freeze_and_collect(process)
        with suppress(ProcessLookupError, PermissionError):
            os.killpg(process.pid, signal.SIGKILL)
        for pid in below:
            _signal(pid, signal.SIGKILL)
        with suppress(OSError):
            process.kill()
    with suppress(subprocess.TimeoutExpired):
        process.wait(timeout=GRACE_SECONDS)


def _own_group() -> dict:
    if os.name == "nt":
        return {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _started_by_run(start: BoundedStart, out: IO[bytes], err: IO[bytes]):
    try:
        done = subprocess.run(
            list(start.argv),
            cwd=start.cwd,
            env=dict(start.environment),
            stdin=start.stdin,
            stdout=out,
            stderr=err,
            timeout=start.seconds,
            check=False,
            **start.placement,
        )
    except subprocess.TimeoutExpired:
        return None
    return done.returncode


def _started_in_a_tree(start: BoundedStart, out: IO[bytes], err: IO[bytes]):
    process = subprocess.Popen(
        list(start.argv),
        cwd=start.cwd,
        env=dict(start.environment),
        stdin=start.stdin,
        stdout=out,
        stderr=err,
        **_own_group(),
        **start.placement,
    )
    try:
        return process.wait(timeout=start.seconds)
    except subprocess.TimeoutExpired:
        _end_tree(process)
        return None


def run_bounded(
    start: BoundedStart, *, tree: bool = False
) -> subprocess.CompletedProcess[bytes] | ProcessTimedOut:
    """The completed process with its output, or what it wrote before it was ended at its time limit.

    A program that cannot start raises OSError, as subprocess does: the caller names the cause."""
    started = _started_in_a_tree if tree else _started_by_run
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        code = started(start, out, err)
        out.seek(0)
        err.seek(0)
        stdout, stderr = out.read(), err.read()
    if code is None:
        return ProcessTimedOut(stdout, stderr)
    return subprocess.CompletedProcess(list(start.argv), code, stdout, stderr)
