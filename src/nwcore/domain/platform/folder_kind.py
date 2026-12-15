"""How a folder is held so that a name inside it is reached without a path that another process can redirect.

DESCRIPTORS: the folder is held as a descriptor, and each name is opened, created, linked or renamed relative to it with no
link followed. HANDLES: the folder is held as a handle, and each name is created or renamed relative to it, and a link is
refused by its attributes when it is opened. NONE: neither exists, so no folder-relative write is made.
"""

from __future__ import annotations

from enum import Enum


class FolderKind(Enum):
    DESCRIPTORS = "descriptors"
    HANDLES = "handles"
    NONE = "none"
