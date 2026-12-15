"""Names the candidate of a handoff with git: the commit HEAD is at, and whether the work tree differs from it.

git is optional. Whatever stops it from answering (git not on PATH, no repository, no commit
yet, no answer within the bound) becomes an Unnamed candidate that keeps the reason: nothing is
raised and nothing is assumed. The run record is not in the work tree (ADR-CORE-003 Amendment 3), so nothing is left out.
"""

from __future__ import annotations

from pathlib import Path

from nwcore.git.git_run import GitTimedOut, GitUnstarted
from nwcore.git.invoke import invoke
from nwexpress.domain.prereview import Candidate, Committed, Modified, Unnamed
from nwexpress.infrastructure.candidate_reader import changed_paths


class CandidateGit:
    TIMEOUT_S = 60

    def read(self, root: Path) -> Candidate:
        top = _answer(root, "rev-parse", "--show-toplevel")
        if isinstance(top, Unnamed):
            return top
        head = _answer(root, "rev-parse", "--verify", "HEAD^{commit}")
        if isinstance(head, Unnamed):
            return head
        status = _answer(root, "status", "--porcelain", "-z", "--untracked-files=all")
        if isinstance(status, Unnamed):
            return status
        changed = changed_paths(status)
        return Modified(head.strip()) if changed else Committed(head.strip())


def _answer(root: Path, *arguments: str) -> str | Unnamed:
    """The text git printed, or the reason the call gave no answer: it did not start, did not finish, or exited non-zero."""
    run = invoke(
        root,
        arguments,
        environment=None,
        timeout=CandidateGit.TIMEOUT_S,
        stdin=b"",
    )
    if isinstance(run, GitTimedOut):
        return Unnamed(f"git {arguments[0]} gave no answer in {run.seconds}s")
    if isinstance(run, GitUnstarted):
        return Unnamed(f"git could not start: {run.strerror or run.reason}")
    if run.code != 0:
        message = " ".join(_text(run.stderr).split()) or "no message"
        return Unnamed(f"git {arguments[0]} exited {run.code}: {message}")
    return _text(run.stdout)


def _text(output: bytes) -> str:
    """The output as text with git's line endings read as newlines, the way the text pipe it replaces read them."""
    decoded = output.decode("utf-8", errors="surrogateescape")
    return decoded.replace("\r\n", "\n").replace("\r", "\n")
