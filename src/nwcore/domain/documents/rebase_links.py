"""Relative Markdown links of copied text, rewritten from their source directory to their target directory."""

from __future__ import annotations

import posixpath
import re


_RELATIVE_LINK = re.compile(r"\[([^\]\n]+)\]\(([^)\s]+)\)")
_URL_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")


def rebase_links(text, source_directory, target_directory):
    """Rewrite each relative link of copied text from its source directory to the target directory.

    A link with a URL scheme, an absolute path or a bare anchor keeps its target. A link whose
    target would leave the repository keeps its words and loses its target.
    """

    def rebase(match):
        label, target = match[1], match[2]
        if _URL_SCHEME.match(target) or target.startswith(("/", "#")):
            return match[0]
        path, hash_sign, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(source_directory, path))
        if resolved == ".." or resolved.startswith("../"):
            return label
        relative = posixpath.relpath(resolved, target_directory)
        return f"[{label}]({relative}{hash_sign}{anchor})"

    return _RELATIVE_LINK.sub(rebase, text)
