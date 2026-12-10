"""The default schema: the shipped schema file that the shipped set declares current.

Pure: a declared file name and the names of the shipped schema files in, a file name out. Nothing is chosen by sort order
or by the shape of a file name; a declaration that names no shipped file is refused.
"""

from __future__ import annotations

from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


def resolve_current(declared: str, shipped: frozenset[str]) -> str:
    """The declared schema file name, when a shipped schema file has exactly that name; otherwise a refusal that names the shipped set."""
    if declared in shipped:
        return declared
    names = ", ".join(sorted(shipped)) or "none"
    raise Refusal(
        refusal_id=RefusalId.PART_INVALID,
        what=f"the declared current schema {declared} is not among the shipped schemas",
        why="a run starts from the declared current schema, so a declaration that names no shipped file would start a run from nothing",
        how=f"declare as current one of the shipped schemas ({names}) by setting current_schema in templates/versions.toml",
    )


def is_unshipped_name(value: str, shipped: frozenset[str], is_file: bool) -> bool:
    """Whether a --schema value is a bare name that the shipped set does not hold and that names no existing file: such a name is refused, never read as a path."""
    if "/" in value or "\\" in value or is_file:
        return False
    return f"{value.removesuffix('.toml')}.toml" not in shipped


def unshipped_name_refusal(
    name: str, shipped: frozenset[str], current: str, init_how: str
) -> Refusal:
    """The refusal of a name that is not shipped: WHAT names it, WHY says why no other schema is read, HOW gives init without a schema and the shipped names."""
    names = ", ".join(sorted(file.removesuffix(".toml") for file in shipped))
    return Refusal(
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        what=f"the schema {name} is not shipped: init creates a workspace from one of the shipped schemas ({names})",
        why="only the latest schema is kept in the tree; an older schema is kept in the git history and is not read by nwexpress, so no workspace can be made from it",
        how=f"{init_how}  # runs with the shipped current schema {current}; or name one of the shipped schemas ({names}) with --schema",
    )
