"""The commit hook files a repository holds, and which of them git would run: values only.

A hook is a file in the effective hook directory of a repository, which git reads from core.hooksPath when that is set.
A file runs only when it is executable and its name does not end in .sample, the suffix of the examples git's templates
ship. The effects that read those files live in nwcore.adapters.lane.hook_git.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.domain.arguments.checks import items_of, refused_by_value
from nwcore.text.exact_text import ExactText


EXECUTABLE_BITS = 0o111
SAMPLE_SUFFIX = ".sample"


@dataclass(frozen=True)
class SourceHook:
    """name: the file name in the hook directory. mode: its permission bits. content: its bytes."""

    name: str
    mode: int
    content: bytes


def _is_source_hook(item: object) -> bool:
    return (
        type(item) is SourceHook
        and type(ExactText.admit(item.name)) is ExactText
        and type(item.mode) is int
        and type(item.content) is bytes
    )


@refused_by_value
def runnable(hooks: tuple[SourceHook, ...]) -> tuple[SourceHook, ...]:
    """The hooks git would run: executable, not a .sample example, in name order."""
    checked = items_of(hooks, tuple, "runnable", "hooks", "SourceHook", _is_source_hook)
    selected = (
        hook
        for hook in checked
        if hook.mode & EXECUTABLE_BITS and not hook.name.endswith(SAMPLE_SUFFIX)
    )
    return tuple(sorted(selected, key=lambda hook: hook.name))
