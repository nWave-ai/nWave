"""The kinds of a location row: how the folder a row names is decided (ADR-CORE-003 Amendment 1, A1).

key: a configurable folder, whose value a configuration key of the key table gives; the row names the key.
child: a fixed name below the folder of its parent row; the name is the row's segment.
git-derived: a path the git port answers; the row names the --git-path name, or none for the common directory itself.
system: a folder of the operating system's temporary folder, named by a prefix, or the home folder when the segment is empty.
package: a read-only resource found from the installed package; the segment is empty for the package root.
"""

from __future__ import annotations

from enum import StrEnum


class LocationKind(StrEnum):
    KEY = "key"
    CHILD = "child"
    GIT_DERIVED = "git-derived"
    SYSTEM = "system"
    PACKAGE = "package"
