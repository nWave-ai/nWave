"""The lane open's flavour of nwexpress: a worktree at <lanes.root>/<feature> of the repository, on the branch lane/<feature>,
with a lane temporary folder under the cache folder, the commit hooks and the trunk guard installed, and the storage policy of the
repository. nwcore opens the lane; this module declares the flavour, places the worktree by the one rule of nwcore, reads
the storage policy the flavour names, and turns the result into the values the lane open verb prints.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters import pre_commit_install
from nwcore.adapters.storage.settings_reader import read_storage_policy
from nwcore.domain.arguments.argument_refused import ArgumentRefused
from nwcore.domain.lane.placement import LanePlacementRefused, lane_placement
from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX
from nwcore.domain.storage.refusal import StorageSettingsRefused
from nwcore.lane.open import (
    BaseRule,
    LaneFlavour,
    LaneLayout,
    LaneRefused,
    OpenRequest,
    open_lane,
)
from nwcore.lane.open.refusal_kind import RefusalKind
from nwdes.configuration.retired_storage_keys import RETIRED_STORAGE_KEYS
from nwexpress.application.clone_made import CloneMade
from nwexpress.application.clone_words import clone_note, clone_refusal
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.declared_tiers import cache_folder_declared
from nwexpress.infrastructure.lane_settings import (
    configured_lanes_root,
    configured_open_limit,
    configured_trunk,
)


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.domain.storage.policy import StoragePolicy


def open_lane_feature(
    repo_root: str,
    feature: str,
    base: str,
    min_free_gib: int | None = None,
    authorized_by: str | None = None,
) -> CloneMade:
    """Opens the delivery lane of feature in the repository at repo_root: its worktree at <lanes.root>/<feature> of that
    repository, on the branch lane/<feature>, from the revision base. min_free_gib is the --min-free-gib flag when it was given;
    authorized_by is the --authorized-by words, given when the open is at lanes.open_limit. Raises the open's Refusal when the
    lane cannot be opened."""
    root = Path(repo_root).absolute()
    home = Path.home()
    dest = root / worktree_relative(configured_lanes_root(root, home), feature)
    request = OpenRequest.of(feature, base, root, dest, words=authorized_by)
    if isinstance(request, LaneRefused):
        raise clone_refusal(request, repo_root) from None
    cache = cache_folder_declared(root, home)
    flavour = clone_flavour(
        home,
        cache,
        min_free_gib,
        configured_trunk(root, home),
        configured_open_limit(root, home),
    )
    outcome = open_lane(request, flavour)
    if isinstance(outcome, LaneRefused):
        raise clone_refusal(outcome, repo_root) from None
    return CloneMade(
        dest=outcome.folder,
        branch=outcome.branch,
        commit=outcome.commit,
        folder=outcome.lane_folder,
        hooks=outcome.hooks,
        warnings=tuple(clone_note(note) for note in outcome.notes),
        authorized_by=outcome.authorized_by,
    )


def worktree_relative(lanes_root: str, feature: str) -> str:
    """The folder of the feature relative to the repository root, under lanes_root. It is the one placement rule of nwcore
    (lane_placement), the rule nwdes lane open calls too; a root or a feature that cannot be placed is refused with the
    rule's words. Pure: the caller reads lanes_root."""
    try:
        relative = lane_placement(lanes_root, feature)
    except LanePlacementRefused as refused:
        raise Refusal(
            refused.what,
            refused.why,
            refused.how,
            refusal_id=RefusalId.USAGE_INVALID,
        ) from None
    if isinstance(relative, ArgumentRefused):
        raise Refusal(
            "lanes.root is not text",
            "the lanes root is a folder path inside the repository, so it is text",
            "declare lanes.root as a relative folder path such as lanes",
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
        )
    return relative


def clone_flavour(
    home: Path,
    cache: Path,
    min_free_gib: int | None,
    trunk: str | None = None,
    open_limit: int | None = None,
) -> LaneFlavour:
    """The lane open's declaration: lane/ branches, the lane temporary folder under the cache folder, the request's base, the
    guards on, the lanes folder excluded from the checkout's status, and the storage policy read from the repository and the
    global configuration, with the command's threshold when its flag gives one. The configured trunk and the open limit are
    what the open limit counts against; the base of this flavour is the request's own, never the trunk."""
    return LaneFlavour(
        branch_prefix=LANE_BRANCH_PREFIX,
        layout=LaneLayout.DESTINATION,
        base_rule=BaseRule.REQUEST,
        trunk=trunk,
        guards=True,
        hooks_installer=pre_commit_install.install,
        storage=_storage_reader(home, min_free_gib),
        cache=cache,
        excludes_lanes=True,
        open_limit=open_limit,
    )


def _storage_reader(
    home: Path, min_free_gib: int | None
) -> Callable[[Path], StoragePolicy | LaneRefused]:
    """Reads the storage policy of a checkout; an unusable setting is a refusal with the reader's own words."""

    def read(checkout: Path) -> StoragePolicy | LaneRefused:
        try:
            return read_storage_policy(
                checkout, home, RETIRED_STORAGE_KEYS, min_free_gib
            )
        except StorageSettingsRefused as refusal:
            return LaneRefused(
                RefusalKind.STORAGE_SETTINGS,
                (("what", refusal.what), ("why", refusal.why), ("how", refusal.how)),
            )

    return read
