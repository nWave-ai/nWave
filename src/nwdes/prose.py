"""Prose assets: the public prose the examiner reads and the prose-only classifier decides from.

A pure leaf: it imports nothing from nwdes, so the handoff, the packets and the shell probe all
decide public prose from the same patterns and cannot diverge. The glob matching is nwcore's;
this module owns which patterns are prose.

The examiner's public set is the default patterns plus the patterns a project declares; the prose-only classifier keeps the defaults.
"""

from nwcore.paths.glob_pattern import GlobPattern, matches_any


# The default public prose: the guides, skills, templates and agents, as Markdown and template files.
DEFAULT_ROOTS = ("docs/guides", "nWave/skills", "nWave/templates", "nWave/agents")
DEFAULT_PATTERNS = tuple(
    GlobPattern(f"{root}/**{suffix}")
    for root in DEFAULT_ROOTS
    for suffix in (".md", ".tmpl")
)


def examined_patterns(declared) -> tuple[GlobPattern, ...]:
    """The default patterns followed by the declared ones, each pattern once."""
    return tuple(dict.fromkeys((*DEFAULT_PATTERNS, *declared)))


def is_prose_path(path) -> bool:
    return matches_any(path, DEFAULT_PATTERNS)


def prose_only(paths) -> bool:
    """True when there is at least one path and every path is a prose asset."""
    paths = tuple(paths)
    return bool(paths) and all(is_prose_path(path) for path in paths)
