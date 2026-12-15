"""Pure readers of git's text output for the worktree facts the lane decides on. They receive the decoded text of one
git run and return its entries; no process, file or path resolution happens here.
"""

from __future__ import annotations

from nwcore.domain.arguments.checks import exact_text, refused_by_value


@refused_by_value
def holder_paths(porcelain: str, branch: str) -> tuple[str, ...]:
    """Every worktree path git's porcelain worktree list gives for refs/heads/<branch>, in the listed order."""
    text = exact_text(porcelain, "holder_paths", "porcelain")
    name = exact_text(branch, "holder_paths", "branch")
    holders: list[str] = []
    path: str | None = None
    for line in text.splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree ") :]
        elif line == f"branch refs/heads/{name}" and path is not None:
            holders.append(path)
    return tuple(holders)


@refused_by_value
def status_paths(porcelain_z: str) -> tuple[str, ...]:
    """The paths of git status --porcelain=v1 -z: each entry is two status letters, a space, then the path."""
    text = exact_text(porcelain_z, "status_paths", "porcelain_z")
    return tuple(entry[3:] for entry in text.split("\0") if entry)


@refused_by_value
def nul_paths(listing: str) -> tuple[str, ...]:
    """The non-empty entries of a NUL-separated git listing."""
    text = exact_text(listing, "nul_paths", "listing")
    return tuple(path for path in text.split("\0") if path)


@refused_by_value
def unintegrated_shas(cherry: str) -> tuple[str, ...]:
    """The commits git cherry marks with + : those with no patch-equivalent commit on the trunk."""
    text = exact_text(cherry, "unintegrated_shas", "cherry")
    return tuple(
        line.split(" ", 1)[1].strip()
        for line in text.splitlines()
        if line.startswith("+ ")
    )


@refused_by_value
def commit_words(listing: str) -> tuple[str, ...]:
    """The non-empty whitespace-separated words of a git revision listing."""
    text = exact_text(listing, "commit_words", "listing")
    return tuple(word for word in text.split() if word)
