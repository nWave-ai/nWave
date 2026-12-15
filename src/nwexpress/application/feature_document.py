"""Where `nwexpress document` persists a document: one file of the nwexpress folder below the feature folder of the lane.

The feature is the lane's: the worktree's branch is lane/<feature>, the name nwdes and nwexpress lane open give it
(nwcore's LANE_BRANCH_PREFIX). A checkout on any other branch, or detached, is not a lane and has no feature folder: the
document is printed and the outcome says it was not written, with the reason.

The feature folder is nwdes's destination. nwdes.destinations.readable_paths lists the files nwdes reads for the feature
(handoff.json, the briefs and their pages); they all lie in one folder, the feature folder, so that folder is the parent of
each. A nwexpress document is written in the nwexpress child of that folder, the row feature.nwexpress.<kind> of the one
location table, so it never shares a name with a file nwdes reads (ADR-CORE-003 A5 P16, B3).

Every refusal names WHAT, WHY and HOW. A refusal is raised before anything is written.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from nwcore.adapters.lane import worktree_git
from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX
from nwexpress.domain.nwdes_source import nwdes_module
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from nwcore.adapters.head_read import HeadRead
    from nwcore.configuration import ConfigurationLocations
    from nwexpress.domain.baseline import Baseline


@dataclass(frozen=True)
class Persisted:
    """The document was written; relative is its path in the repository."""

    relative: str


@dataclass(frozen=True)
class NotPersisted:
    """The document has no feature folder to be written into; reason says why, for the caller to print."""

    reason: str


def persist_document(  # noqa: PLR0913, PLR0917 - each argument is one declared input of the document
    baseline: Baseline,
    home: Path,
    kind: str,
    text: str,
    locations: ConfigurationLocations,
    head: HeadRead | None = None,
) -> Persisted | NotPersisted:
    """Writes text as the document of kind of the lane's feature, or says why it cannot."""
    from nwcore.adapters.atomic_writes import write_atomic

    if baseline.top is None:
        return NotPersisted(
            f"the delivery records no repository ({baseline.reason or 'init recorded none'}), so it has no feature folder"
        )
    repository = Path(baseline.top)
    feature = _lane_feature(repository, head)
    if feature is None:
        return NotPersisted(
            f"{repository} is not a lane: its branch is not {LANE_BRANCH_PREFIX}<feature>, so it has no feature folder; "
            "run document in the lane nwexpress lane open made to persist it"
        )
    relative = document_relative_path(repository, home, feature, kind, locations)
    _refuse_linked_prefix(repository, relative)
    try:
        write_atomic(repository / relative, text.encode("utf-8"))
    except OSError as error:
        raise Refusal(
            refusal_id=RefusalId.WRITE_FAILED,
            what=f"{relative} was not written: {error.strerror or error}",
            why="the file system refused the write, so the document is not in the feature folder",
            how=f"Correct the condition the reason names (permissions or free space) in {repository}, then run the same document command again.",
        ) from None
    return Persisted(relative)


def document_relative_path(
    repository: Path,
    home: Path,
    feature: str,
    kind: str,
    locations: ConfigurationLocations,
) -> str:
    """The repository-relative path of the document of kind for feature; a Refusal when nwdes would not admit the feature."""
    from nwcore.configuration import ConfigurationScope, read_tiers
    from nwcore.result.outcome import Refused
    from nwexpress.configuration.locations import LOCATIONS

    handoff = nwdes_module("nwdes.handoff")
    scope = handoff.build_scope("Feature", feature)
    if isinstance(scope, Refused):
        raise Refusal(
            refusal_id=RefusalId.USAGE_INVALID,
            what=f"the lane branch names the feature {feature!r}, which nwdes does not admit as a feature folder",
            why="a feature folder is one plain lowercase folder name, the same rule nwdes applies to --feature",
            how="Rename the lane: nwexpress lane open --feature <name> with a lowercase name of digits and hyphens, then run document in that lane.",
        )
    keys = nwdes_module("nwdes.configuration.keys")
    mode = nwdes_module("nwdes.configuration.mode").NWDES_TABLE
    readings = read_tiers(
        mode.view((keys.DOCUMENTS_ROOT, keys.NWDES_DIRECTORY, keys.FEATURE_DIRECTORY)),
        replace(
            locations,
            root=repository,
            scope=ConfigurationScope("feature", feature),
        ),
    )
    defects = [defect for reading in readings for defect in reading.defects]
    if defects:
        raise _refusal_of(defects, RefusalId.CONFIGURATION_MALFORMED)
    destinations = nwdes_module("nwdes.destinations")
    folders = {
        PurePosixPath(path).parent.as_posix()
        for path in destinations.readable_paths(readings, scope.value)
    }
    if len(folders) != 1:
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=f"nwdes names {len(folders)} feature folders for {feature!r}, not one",
            why="nwdes's destinations for a feature lie in one folder; a configuration that gives two has no single place for the document",
            how="Make nwdes.feature.directory and the feature tier's nwdes.directory name one folder, then run document again.",
        )
    (directory,) = folders
    return "/".join((directory, *LOCATIONS.segments(f"feature.nwexpress.{kind}")))


def _lane_feature(repository: Path, head: HeadRead | None) -> str | None:
    """The feature of the lane the repository is: the branch name after lane/, or None when it is no lane. head is the
    branch value the command already read for that repository (t-1158); without it the branch is read here."""
    branch = (
        head.branch_name()
        if head is not None and head.checkout == repository
        else worktree_git.current_branch(repository)
    )
    if branch is None or not branch.startswith(LANE_BRANCH_PREFIX):
        return None
    return branch.removeprefix(LANE_BRANCH_PREFIX)


def _refuse_linked_prefix(repository: Path, relative: str) -> None:
    """A document is written only through real folders: a symbolic link on its path would send it outside the delivery."""
    from nwcore.adapters.path_checker import PathChecker
    from nwcore.ports.path_kind import PathKind

    checker = PathChecker()
    parts = PurePosixPath(relative).parts
    for index in range(1, len(parts) + 1):
        prefix = "/".join(parts[:index])
        if checker.kind_no_follow(str(repository / prefix)) is PathKind.LINK:
            raise Refusal(
                refusal_id=RefusalId.POLICY_REFUSED,
                what=f"{prefix} is a symbolic link on the path of the document",
                why="a document is written only through real folders, so that it stays inside the delivery",
                how=f"Remove the link at {prefix} in {repository}, or set nwdes.feature.directory to a folder without links, then run document again.",
            )


def _refusal_of(defects, refusal_id: RefusalId) -> Refusal:
    """One Refusal from nwdes's defects; the id word that leads a defect's WHAT is removed, since the refusal prints it."""
    return Refusal(
        refusal_id=refusal_id,
        what="; ".join(_without_id(defect.what) for defect in defects),
        why="; ".join(defect.why for defect in defects),
        how="; ".join(defect.how for defect in defects),
    )


def _without_id(what: str) -> str:
    for known in RefusalId:
        if what.startswith(f"{known.value}: "):
            return what.removeprefix(f"{known.value}: ")
    return what
