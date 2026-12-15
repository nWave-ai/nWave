"""The decision whether the change between two candidates fixes the form findings of a review and nothing else.

A pure, total function over the files that differ and the places the form findings cite. It reads lines, never a language:
a hunk is a run of changed lines, and it is inside a cited place when it lies within WINDOW lines of a cited line of the same
file. The proof has two halves, both required: every hunk lies near a cited line (nothing else was touched), and every cited
line has a hunk near it (the finding was acted on). A file added, deleted, re-moded or not text, a file no finding cites, or a
citation that names no line defeats the proof, and the review takes a new round. That the declared verification commands give
the same result after the fix is not decided here: the step's own record of those commands is bound to the candidate.
"""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import TYPE_CHECKING

from nwcore.review.file_change import REGULAR_MODES
from nwcore.review.file_reason import FileReason
from nwcore.review.form_fix_only import FormFixOnly
from nwcore.review.not_form_fix_only import NotFormFixOnly


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.review.file_change import FileChange
    from nwcore.review.form_fix_site import FormFixSite


WINDOW = 5
NO_FILE = "(no file)"
Span = tuple[int, int]


def form_fix_only(
    changes: Iterable[FileChange],
    sites: Iterable[FormFixSite],
    window: int = WINDOW,
) -> FormFixOnly | NotFormFixOnly:
    """FormFixOnly when the change touches each cited line and nothing farther than window lines from one; otherwise a
    NotFormFixOnly with a reason for each file or line that defeats it."""
    cited: dict[str, list[int]] = {}
    for site in sites:
        cited.setdefault(site.path, []).append(site.line)
    changed = tuple(changes)
    if not changed:
        return NotFormFixOnly(
            (
                FileReason(
                    NO_FILE,
                    "no file changed since the accepted review, so no finding was fixed",
                ),
            )
        )
    reasons: list[FileReason] = []
    touched: dict[str, set[int]] = {}
    for change in changed:
        lines = cited.get(change.path)
        if lines is None:
            reasons.append(
                FileReason(
                    change.path,
                    "no form finding cites this file, so the change is not a fix of a cited place",
                )
            )
            continue
        spans = _spans(change)
        if isinstance(spans, FileReason):
            reasons.append(spans)
            continue
        for span in spans:
            near = [line for line in lines if _near(span, line, window)]
            if near:
                touched.setdefault(change.path, set()).update(near)
            else:
                reasons.append(
                    FileReason(
                        change.path,
                        f"lines {span[0]}-{span[1]} changed, but no form finding cites a line within {window} lines of them (cited: {', '.join(map(str, sorted(lines)))})",
                    )
                )
    for path, lines in sorted(cited.items()):
        for line in sorted(set(lines) - touched.get(path, set())):
            reasons.append(
                FileReason(
                    f"{path}:{line}",
                    f"the cited line was not fixed: no change lies within {window} lines of it",
                )
            )
    if reasons:
        return NotFormFixOnly(tuple(reasons))
    return FormFixOnly(tuple(sorted(change.path for change in changed)))


def _near(span: Span, line: int, window: int) -> bool:
    return span[0] <= line + window and span[1] >= line - window


def _spans(change: FileChange) -> tuple[Span, ...] | FileReason:
    """The runs of changed lines of one file, in the numbering of the old file; a reason when the file cannot be read as a
    changed regular text file."""
    if change.old is None or change.new is None:
        return FileReason(
            change.path,
            "the file was added or deleted: only a changed file can be a fix of a cited line",
        )
    if (
        change.old_mode != change.new_mode
        or change.new_mode not in REGULAR_MODES
        or change.old_mode not in REGULAR_MODES
    ):
        return FileReason(change.path, "the file mode changed or is not a regular file")
    try:
        old = change.old.decode("utf-8").splitlines()
        new = change.new.decode("utf-8").splitlines()
    except UnicodeDecodeError:
        return FileReason(
            change.path, "the file is not UTF-8 text, so its lines cannot be compared"
        )
    spans: list[Span] = []
    for tag, old_start, old_end, _, _ in SequenceMatcher(
        None, old, new, autojunk=False
    ).get_opcodes():
        if tag == "equal":
            continue
        spans.append(
            (old_start + 1, old_end)
            if old_end > old_start
            else (old_start, old_start + 1)
        )
    return tuple(spans)
