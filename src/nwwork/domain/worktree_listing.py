"""Parse the text of `git worktree list --porcelain` into worktree values.

The listing is blocks of lines separated by a blank line; a block starts with the line `worktree
<path>`, and may hold `branch <ref>`, `detached`, `bare`, `locked` or `prunable <reason>`. The parse is
total: a block without a path is ignored, and every other line is read only by its keyword.
"""

from nwwork.domain.worktree import Worktree


def _block_worktree(lines: list[str]) -> Worktree | None:
    path = None
    branch = None
    prunable = False
    for line in lines:
        keyword, _, value = line.partition(" ")
        if keyword == "worktree":
            path = value
        elif keyword == "branch":
            branch = value
        elif keyword == "prunable":
            prunable = True
    if path is None:
        return None
    return Worktree(path=path, branch=branch, prunable=prunable)


def parse_worktree_listing(text: str) -> tuple[Worktree, ...]:
    blocks: list[list[str]] = [[]]
    for line in text.splitlines():
        if line == "":
            blocks.append([])
        else:
            blocks[-1].append(line)
    worktrees = (_block_worktree(block) for block in blocks if block)
    return tuple(worktree for worktree in worktrees if worktree is not None)
