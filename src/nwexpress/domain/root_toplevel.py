"""The top-level folder of a delivery root, as the command's admission read it (t-1142).

Admission asks git for the top level of the root once. Every later read of that root in the same command takes it from
this value, so git is not asked the same question twice in one run. A value with no path means the root is not inside a
work tree. The path is text here: the domain holds no path type, and the adapters that read files convert it.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Toplevel:
    """The resolved top of the work tree holding a root, as text; None when the root is not inside one."""

    path: str | None
