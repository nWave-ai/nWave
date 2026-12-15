"""The decision whether the change between two candidates is prose only: a pure, total function over the files that differ.

Default is refusal. A change is prose only when every changed file is proven to be form (ProseOnly); a file that cannot be
read, parsed or classified makes the whole change NotProseOnly, with one reason per such file, so the old path (a new
review round) applies. Nothing here weakens the independent review of behaviour: it only recognises changes that have none.

What counts as prose:
- a brief (a path the rules name as a brief), by the owner decision of 4 Dec 2026: the brief reports a review and is not
  what was reviewed;
- a `.py` file whose syntax tree is identical once docstrings are removed, and whose comments and docstrings no tool reads
  (python_prose);
- a `.md`, `.markdown` or `.txt` file under a root the project declares prose, added or changed, a regular file, UTF-8 text.
Everything else is not prose: any other extension, a file deleted or added (a rename is both), a mode change, a symbolic
link, a binary, a document outside the declared roots, and an empty change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.review.file_change import REGULAR_MODES
from nwcore.review.file_reason import FileReason
from nwcore.review.not_prose_only import NotProseOnly
from nwcore.review.path_pattern import covers
from nwcore.review.prose_file import ProseFile
from nwcore.review.prose_kind import ProseKind
from nwcore.review.prose_only import ProseOnly
from nwcore.review.python_prose import python_difference


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.review.file_change import FileChange
    from nwcore.review.prose_rules import ProseRules


PYTHON_SUFFIX = ".py"
DOCUMENT_SUFFIXES = (".md", ".markdown", ".txt")
NO_FILE = "(no file)"
_ADDED_OR_DELETED = "the file was added or deleted (a rename is a deletion and an addition): only a changed file can be proven to be prose"


def prose_only(
    changes: Iterable[FileChange], rules: ProseRules
) -> ProseOnly | NotProseOnly:
    """ProseOnly when every changed file is proven to be form; otherwise NotProseOnly with a reason for each file that is not."""
    judged = tuple(_judge(change, rules) for change in sorted(changes, key=_path))
    if not judged:
        return NotProseOnly(
            (
                FileReason(
                    NO_FILE,
                    "no file differs between the two candidates, so there is no prose change to carry a review over",
                ),
            )
        )
    refused = tuple(item for item in judged if isinstance(item, FileReason))
    if refused:
        return NotProseOnly(refused)
    return ProseOnly(tuple(item for item in judged if isinstance(item, ProseFile)))


def _path(change: FileChange) -> str:
    return change.path


def _judge(change: FileChange, rules: ProseRules) -> ProseFile | FileReason:
    if any(covers(pattern, change.path) for pattern in rules.briefs):
        return ProseFile(change.path, ProseKind.BRIEF)
    if change.path.endswith(DOCUMENT_SUFFIXES):
        return _document(change, rules)
    if change.old is None or change.new is None:
        return FileReason(change.path, _ADDED_OR_DELETED)
    if change.path.endswith(PYTHON_SUFFIX):
        return _python(change, change.old, change.new)
    return FileReason(
        change.path,
        "the file is neither Python nor a markdown or text document, so it is not proven to be prose",
    )


def _mode_reason(change: FileChange) -> str | None:
    if change.new_mode not in REGULAR_MODES or (
        change.old_mode is not None and change.old_mode != change.new_mode
    ):
        return f"the file mode changed or is not a regular file ({change.old_mode} to {change.new_mode})"
    return None


def _python(change: FileChange, old: bytes, new: bytes) -> ProseFile | FileReason:
    reason = _mode_reason(change) or python_difference(old, new)
    return (
        ProseFile(change.path, ProseKind.PYTHON)
        if reason is None
        else FileReason(change.path, reason)
    )


def _document(change: FileChange, rules: ProseRules) -> ProseFile | FileReason:
    if not any(covers(root, change.path) for root in rules.roots):
        declared = ", ".join(rules.roots) if rules.roots else "none"
        return FileReason(
            change.path,
            f"the document is outside the prose roots the project declares (prose.roots: {declared})",
        )
    if change.new is None:
        return FileReason(change.path, _ADDED_OR_DELETED)
    reason = _mode_reason(change)
    if reason is None and not all(
        _is_text(side) for side in (change.old, change.new) if side is not None
    ):
        reason = "the document is not UTF-8 text"
    return (
        ProseFile(change.path, ProseKind.DOCUMENT)
        if reason is None
        else FileReason(change.path, reason)
    )


def _is_text(content: bytes) -> bool:
    if b"\0" in content:
        return False
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True
