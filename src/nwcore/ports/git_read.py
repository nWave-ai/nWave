"""The outcome of one git read a tool makes: git answered with an exit code its caller accepts (GitAnswer), or it failed (GitFailed)."""

from __future__ import annotations

from nwcore.ports.git_answer import GitAnswer
from nwcore.ports.git_failed import GitFailed


GitRead = GitAnswer | GitFailed
