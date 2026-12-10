"""The facts a lane cleanup is judged on, read by the shell: the lane's record (an empty record when the lane has none), the
observations, the declared disposable patterns and whether those patterns could be read, and whether the candidate commit
flag holds a commit."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CleanupFacts:
    lane: dict
    observed: dict
    patterns: tuple
    patterns_known: bool
    candidate_known: bool
