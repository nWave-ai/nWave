"""The facilities a host reports, as plain values read by an adapter. Nothing is decided here."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformFacts:
    """directory_flag: the host has an open flag for a directory. no_follow_flag: it has a flag that refuses a link.
    descriptor_relative: the host opens, links, stats, removes, creates and renames a name relative to a directory descriptor.
    handle_calls: the host offers the folder-handle calls of the handle adapter (the native file calls and a handle to a folder).
    flock_available: the advisory whole-file lock module imports. byte_range_available: the byte-range lock module imports."""

    directory_flag: bool
    no_follow_flag: bool
    descriptor_relative: bool
    handle_calls: bool
    flock_available: bool
    byte_range_available: bool
