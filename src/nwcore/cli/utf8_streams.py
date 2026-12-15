"""The process's output streams as UTF-8, so a character a locale cannot print reaches the terminal as a backslash escape."""

from __future__ import annotations

import io
import sys


def utf8_output_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        # In-process callers may replace a stream with a StringIO, which has no encoding to set.
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
