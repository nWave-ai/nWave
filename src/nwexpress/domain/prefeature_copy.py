"""The pre-feature copy of a probe: where the probe makes it, and the property that admits a root as such a copy.

A probe judges each case on a pre-feature side: a git linked worktree at the base commit recorded in the workspace
baseline, with HEAD detached (it names no branch). The probe creates it at location(). Admission does not look at any
name or path: a root is admitted as a pre-feature copy by four facts alone: it is a linked worktree (not the primary
tree, not an archive copy), it belongs to the same repository as the anchor (same git common directory), its HEAD is
detached, and its HEAD is the base commit this workspace recorded. The shell reads those facts from git; this module
decides from them.

Declared widening: a person's own detached linked worktree of the same repository at exactly the recorded base commit
satisfies the same four facts, so it is admitted for workspace verbs as the pre-feature tree by property. A branch-checked
out sibling worktree at the base is still refused.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from pathlib import Path


TREE_NAME = "red-tree"


def location(workspace_directory: Path) -> Path:
    """The folder a probe makes its pre-feature copy in, inside the workspace: the one place the probe writes it."""
    return workspace_directory / TREE_NAME


@dataclass(frozen=True)
class PrefeatureFacts:
    """linked: the root is a git linked worktree. root_common: the git common directory of the root, or None when it
    cannot be read. anchor_common: the git common directory of the anchor, or None. head_detached: the root's HEAD names
    no branch. head: the commit HEAD names in the root, or None. base: the base commit the workspace recorded, or None."""

    linked: bool
    root_common: str | None
    anchor_common: str | None
    head_detached: bool
    head: str | None
    base: str | None


def is_prefeature_copy(facts: PrefeatureFacts) -> bool:
    """True only for a detached linked worktree of the anchor's repository whose HEAD is the recorded base commit."""
    return (
        facts.linked
        and facts.root_common is not None
        and facts.root_common == facts.anchor_common
        and facts.head_detached
        and facts.head is not None
        and facts.head == facts.base
    )
