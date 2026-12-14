"""Admits the root of a delivery command or raises its refusal; the git reads sit behind nwcore.adapters.lane.hook_git.

Called before any write, hook installation or record, so a refused root is left exactly as it was. A root is also
admitted when it is a linked worktree of the anchor's repository at the base commit the workspace recorded: the
probe's pre-feature copy. The facts are gathered here and the decision is the domain's (prefeature_copy). A read that
fails there means the root is not judged a copy, so it keeps today's refusal text.

The HEAD and branch answers of the root are read once, here, when the decision needs them, and returned with the top level
(Admission) so the command's later readers take them as a value (t-1158).
"""

from __future__ import annotations

from pathlib import Path

from nwcore.adapters.checkout_reads import CheckoutReads
from nwcore.adapters.head_read import HeadRead, read_head
from nwcore.adapters.lane import hook_git as git_hooks
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwexpress.application.admission import Admission
from nwexpress.configuration.admission_vocabulary import SCOPE_DELIVERY_ROOT
from nwexpress.configuration.git_private import PRIVATE_GIT_PATH
from nwexpress.domain.delivery_root import MARKER_KEY, RootFacts, root_refusal
from nwexpress.domain.prefeature_copy import PrefeatureFacts, is_prefeature_copy
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.root_toplevel import Toplevel
from nwexpress.infrastructure.admission_tables import precondition_table


def require_delivery_root(  # noqa: PLR0913 - each argument is one declared input of the admission
    root: Path,
    *,
    anchor: str | None,
    command: str,
    base: str | None = None,
    reads: CheckoutReads | None = None,
    head: HeadRead | None = None,
) -> Admission:
    """Raises the refusal when root is neither a worktree the lane open command made nor a linked worktree, or is not the root
    init ran in; a linked worktree of the anchor's repository at the base commit is admitted as the pre-feature copy. Returns
    the top level it read, and the HEAD answers of that top when the decision read them. head is a value the command already
    read for the same top; it is used as given, and without it (or for another top) the answers are read here."""
    reads = CheckoutReads(PRIVATE_GIT_PATH) if reads is None else reads
    try:
        top = reads.toplevel(root)
        marker = None if top is None else git_hooks.clone_marker(top, MARKER_KEY)
        linked = top is not None and reads.linked(top)
    except GitHooksError as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the root {root} cannot be checked as a delivery worktree or clone: {error}",
            why="a delivery admits only a worktree the lane open command made or a git linked worktree; without a readable git directory the tool cannot tell those from the primary checkout",
            how=f"make {root} a readable git work tree (git -C {root} status must succeed), or open the delivery lane with 'nwexpress lane open --repo-root <your checkout> --feature <name> --base HEAD', then run {command} from inside it",
        ) from None
    head_read = _head_for(top, linked, anchor, base, head)
    facts = RootFacts(
        root=str(root.resolve() if top is None else top),
        marked=top is not None and marker == str(top),
        anchor=anchor,
        linked=linked,
        prefeature=(
            top is not None
            and head_read is not None
            and _is_prefeature(reads, top, linked, anchor, base, head_read)
        ),
    )
    refusal = root_refusal(
        facts, command=command, table=precondition_table(SCOPE_DELIVERY_ROOT)
    )
    if refusal is not None:
        raise refusal
    return Admission(Toplevel(None if top is None else str(top)), head_read)


def is_prefeature_root(
    root: Path,
    anchor: str,
    base: str,
    reads: CheckoutReads | None = None,
    head: HeadRead | None = None,
) -> bool:
    """True when root is the workspace's own pre-feature copy: a linked worktree of the anchor's repository at the base commit.
    Used by the run resolver, so the copy a probe runs in is located at the clone the run was initialized in. head is the HEAD
    value the command already read for the same top; without it the answers are read here."""
    reads = CheckoutReads(PRIVATE_GIT_PATH) if reads is None else reads
    try:
        top = reads.toplevel(root)
        linked = top is not None and reads.linked(top)
    except GitHooksError:
        return False
    head_read = _head_for(top, linked, anchor, base, head)
    return (
        top is not None
        and head_read is not None
        and _is_prefeature(reads, top, linked, anchor, base, head_read)
    )


def _head_for(
    top: Path | None,
    linked: bool,
    anchor: str | None,
    base: str | None,
    head: HeadRead | None,
) -> HeadRead | None:
    """The HEAD answers the pre-feature decision of top needs: None when it needs none (no top, not a linked worktree, or no
    anchor or base), else the given value when it is of top, else read now."""
    if top is None or not linked or anchor is None or base is None:
        return None
    if head is not None and head.checkout == top:
        return head
    return read_head(top)


def _is_prefeature(  # noqa: PLR0913, PLR0917 - each argument is one declared input of the decision
    reads: CheckoutReads,
    top: Path,
    linked: bool,
    anchor: str | None,
    base: str | None,
    head: HeadRead,
) -> bool:
    if not linked or anchor is None or base is None:
        return False
    return is_prefeature_copy(
        PrefeatureFacts(
            linked=linked,
            root_common=_text(reads.common(top)),
            anchor_common=_text(reads.common(Path(anchor))),
            head_detached=head.detached(),
            head=head.head_commit(),
            base=base,
        )
    )


def _text(path: Path | None) -> str | None:
    return None if path is None else str(path)
