"""One defect of a plugin manifest, stated as what failed, why it matters, and how to fix it.

A manifest is read in one pass, so a reader returns every defect it finds, each as one of these values; a defect never stops
the reading of the others.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ManifestDefect:
    what: str
    why: str
    how: str
