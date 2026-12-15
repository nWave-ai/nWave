"""What the project declares prose: the roots under which a markdown or text file is form, and the patterns of the briefs.

Both are data the shell reads (the roots from the project's configuration, the briefs from the owner decision of
4 Dec 2026); nothing here is a constant of the decision. Default is refusal: no root, no document is prose."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ProseRules:
    roots: tuple[str, ...]
    briefs: tuple[str, ...]
