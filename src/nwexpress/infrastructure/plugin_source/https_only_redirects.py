"""The redirect policy of the archive fetch: urllib follows a redirect only to an https address, and refuses any other."""

from __future__ import annotations

import urllib.error
import urllib.request


class HttpsOnlyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(  # noqa: PLR0913, PLR0917 - the signature urllib's redirect handler defines
        self, req, fp, code, msg, headers, newurl
    ):
        if not newurl.startswith("https://"):
            raise urllib.error.HTTPError(
                newurl,
                code,
                "a redirect to a non-https address is refused",
                headers,
                fp,
            )
        return super().redirect_request(req, fp, code, msg, headers, newurl)
