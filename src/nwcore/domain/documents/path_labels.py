"""Path labels: a path printed relative to its root when both are absolute POSIX strings, else the path unchanged.

Pure string rule: it reads no file and asks no system for the working directory.
"""

from __future__ import annotations

import posixpath


def relative_path(path, root):
    return (
        posixpath.relpath(path, root)
        if root is not None and posixpath.isabs(root) and posixpath.isabs(path)
        else path
    )
