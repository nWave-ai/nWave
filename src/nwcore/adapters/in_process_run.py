"""The default in-process run: a fresh temporary root per run, the case's input tree written into it, the subject called in
this process with its standard streams captured, and the output tree recorded.

The mechanics mirror the in-process runners of the test suite (stream redirection, a replaced standard input, and
SystemExit read as the exit code) and are reproduced here because a source module may not import from the tests.
"""

from __future__ import annotations

import contextlib
import inspect
import io
import shutil
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.tree_snapshot import materialise, snapshot
from nwcore.domain.equivalence.execution import Execution
from nwcore.domain.equivalence.observation import Observation
from nwcore.ports.run_unavailable import RunUnavailable


if TYPE_CHECKING:
    from nwcore.domain.equivalence.case import Case
    from nwcore.ports.subject import Subject


class InProcessRun:
    def run(self, subject: Subject, case: Case) -> Execution | RunUnavailable:
        try:
            root = Path(tempfile.mkdtemp(prefix="nwcore-equivalence-"))
        except OSError as error:
            return RunUnavailable(
                f"could not create a temporary root: {error.strerror or error}"
            )
        try:
            written = materialise(root, case.files)
            if isinstance(written, RunUnavailable):
                return written
            code, raised, stdout, stderr = _invoke(subject, case, str(root))
            tree = snapshot(root)
            if isinstance(tree, RunUnavailable):
                return tree
            observation = Observation(code, raised, stdout, stderr, tree)
            return Execution(str(root), observation)
        finally:
            shutil.rmtree(root, ignore_errors=True)


def _invoke(
    subject: Subject, case: Case, root: str
) -> tuple[int, str | None, str, str]:
    stdout, stdout_bytes = _capture()
    stderr, stderr_bytes = _capture()
    standard_input = sys.stdin
    sys.stdin = io.TextIOWrapper(
        io.BytesIO(case.stdin),
        encoding="utf-8",
        errors="surrogateescape",
        newline="",
    )
    code, raised = 0, None
    try:
        with (
            contextlib.redirect_stdout(stdout),
            contextlib.redirect_stderr(stderr),
            contextlib.chdir(root),
        ):
            try:
                code = _exit_code(_call(subject, case.argv, root), stderr)
            except SystemExit as stop:
                code = _exit_code(stop.code, stderr)
            except Exception as error:
                raised = f"{type(error).__qualname__}: {error}"
                code = 1
    finally:
        sys.stdin = standard_input
    stdout.flush()
    stderr.flush()
    return code, raised, _text(stdout_bytes), _text(stderr_bytes)


def _capture() -> tuple[io.TextIOWrapper, io.BytesIO]:
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(
        buffer,
        encoding="utf-8",
        errors="surrogateescape",
        newline="",
        write_through=True,
    )
    return stream, buffer


def _text(buffer: io.BytesIO) -> str:
    return buffer.getvalue().decode("utf-8", "surrogateescape")


def _exit_code(value: object, stderr: io.TextIOWrapper) -> int:
    if value is None:
        return 0
    if isinstance(value, int):
        return value
    print(value, file=stderr)
    return 1


def _call(subject: Subject, argv: tuple[str, ...], root: str) -> object:
    if _takes_root(subject):
        return subject(argv, root)
    return subject(argv)


def _takes_root(subject: Subject) -> bool:
    try:
        parameters = inspect.signature(subject).parameters.values()
    except (TypeError, ValueError):
        return True
    if any(item.kind is inspect.Parameter.VAR_POSITIONAL for item in parameters):
        return True
    positional = [
        item
        for item in parameters
        if item.kind
        in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
    ]
    return len(positional) >= 2
