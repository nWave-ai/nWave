"""The fetch of a plugin archive over anonymous HTTPS, through the standard library: the one network path of the plugin add.

The archive of a commit is the zip at codeload.github.com/OWNER/NAME/zip/COMMIT. The request carries no header and no token. The
transport is given to the adapter (urllib's opener in the shell), with a timeout of 30 seconds, and it follows a redirect only to
an https address. The response is read up to the archive limit of the domain (one definition, archive_unpack.ARCHIVE_LIMIT); a
larger one is refused. Every answer is mapped to a failure kind here: 404 and 410 are a commit or repository that does not exist;
a connection failure, a TLS failure, 403, 429, a 5xx status or any other status is a host that could not be reached. No transport
exception leaves this module.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from typing import TYPE_CHECKING

from nwexpress.application.plugin_source.fetch_failure import FetchFailure
from nwexpress.application.plugin_source.fetch_refused import FetchRefused
from nwexpress.domain.plugin_source.archive_unpack import ARCHIVE_LIMIT
from nwexpress.infrastructure.plugin_source.https_only_redirects import (
    HttpsOnlyRedirects,
)


if TYPE_CHECKING:
    from collections.abc import Callable
    from contextlib import AbstractContextManager
    from typing import BinaryIO

    from nwexpress.domain.plugin_source.commit_id import CommitId
    from nwexpress.domain.plugin_source.github_repository import GithubRepository


ARCHIVE_HOST = "https://codeload.github.com/"
TIMEOUT_SECONDS = 30
_MISSING_STATUSES = frozenset({404, 410})


class HttpsArchiveFetch:
    def __init__(
        self,
        transport: Callable[..., AbstractContextManager[BinaryIO]],
    ) -> None:
        self._transport = transport

    def fetch(
        self, repository: GithubRepository, commit: CommitId
    ) -> bytes | FetchRefused:
        url = f"{ARCHIVE_HOST}{repository.reference}/zip/{commit.value}"
        try:
            with self._transport(url, timeout=TIMEOUT_SECONDS) as response:
                body = response.read(ARCHIVE_LIMIT + 1)
        except urllib.error.HTTPError as error:
            if error.code in _MISSING_STATUSES:
                return FetchRefused(FetchFailure.COMMIT_NOT_FOUND, f"HTTP {error.code}")
            return FetchRefused(FetchFailure.HOST_UNREACHABLE, f"HTTP {error.code}")
        except (urllib.error.URLError, OSError, ValueError) as error:
            return FetchRefused(FetchFailure.HOST_UNREACHABLE, _error_text(error))
        if len(body) > ARCHIVE_LIMIT:
            return FetchRefused(
                FetchFailure.TOO_LARGE, f"more than {ARCHIVE_LIMIT} bytes"
            )
        return body


def _error_text(error: BaseException) -> str:
    reason = getattr(error, "reason", None)
    return str(reason if reason is not None else error)


def https_only_transport() -> Callable[..., AbstractContextManager[BinaryIO]]:
    """urllib's opener for the archive fetch: a redirect to anything but an https address is refused."""
    return urllib.request.build_opener(HttpsOnlyRedirects()).open
