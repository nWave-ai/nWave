"""Why an archive could not be fetched: the host could not be reached, the commit does not exist, or the archive is too large."""

from __future__ import annotations

from enum import StrEnum


class FetchFailure(StrEnum):
    HOST_UNREACHABLE = "host-unreachable"
    COMMIT_NOT_FOUND = "commit-not-found"
    TOO_LARGE = "too-large"
