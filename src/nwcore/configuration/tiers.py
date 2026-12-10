"""The tier names of the configuration reader, highest precedence first.

scope is the file of one feature or epic, repository is the project file, global is the user file outside the
repository. A key declares the tiers that may set it; precedence is always scope, repository, global, then default.
"""

from __future__ import annotations


SCOPE = "scope"
REPOSITORY = "repository"
GLOBAL = "global"

PRECEDENCE = (SCOPE, REPOSITORY, GLOBAL)
ALL_TIERS = frozenset(PRECEDENCE)
REPOSITORY_TIERS = frozenset({REPOSITORY, GLOBAL})
GLOBAL_TIER = frozenset({GLOBAL})
SCOPE_TIER = frozenset({SCOPE})
