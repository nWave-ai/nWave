"""Resolves a run from --feature and --repo-root (ADR-CORE-003 row 14; P12, Amendment 3).

The run record folder of feature F is <checkout>/.git/nwdes/nwexpress/F (in a lane, its worktree's admin folder): the private
folder of the checkout, which holds the state, the kit, the output, the probes and the lock. Without --repo-root the clone root is the current directory. With --repo-root R the clone root is
resolved in this order (ADR-CORE-003, the resolution rule):

1. the lane folder R/<lanes.root>/F when it exists: the run's own checkout, initialized or not (init runs in a fresh lane);
2. the repository R itself when the run record is anchored there (the workspace was initialized in R, with R as its top);
3. otherwise a refusal, before the workspace or any state is read. A closed lane keeps no run (Amendment 3, C2): nothing is
   read from the trunk.

The run record (journal, review log, answers, size, examine level, mode, strategy, schema, baseline, kit record) is the nwexpress
child of the private folder of the clone root (git's answer for --git-path nwdes). REQUEST is the nwexpress child of the
feature folder, a decision file.

"Initialized" is the base's Workspace.is_initialized(), decided by the verbs that read the workspace, not here.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from nwcore.adapters.checkout_reads import CheckoutReads
from nwcore.adapters.git_query import git_output
from nwcore.adapters.head_read import HeadRead, read_head
from nwcore.configuration import ConfigurationLocations
from nwcore.domain.command_spec.argument_spec import ArgumentSpec
from nwcore.domain.lane.git_hooks_error import GitHooksError
from nwcore.git.git_run import GitResult
from nwcore.git.invoke import invoke
from nwcore.result.outcome import Refused
from nwexpress.configuration.git_private import PRIVATE_GIT_PATH
from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.delivery_root import LaneFacts, unreadable_root_refusal
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure.baseline_store import BaselineStore
from nwexpress.infrastructure.lane_settings import configured_lanes_root
from nwexpress.infrastructure.workspace import Workspace


if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from nwexpress.domain.baseline import Baseline


def _unlocatable(feature: str, refused: Refusal, reader: str) -> Refusal:
    """A configuration refusal of the reader that names the run's folder: the run cannot be located until the file reads."""
    return Refusal(
        refused.what,
        why=(
            f"the {reader} this file declares names where the run {feature!r} is, so the run cannot be located "
            f"until the file is readable: {refused.why}"
        ),
        how=refused.how,
        refusal_id=RefusalId.CONFIGURATION_MALFORMED,
    )


def _git_refuses_checkout(checkout: Path) -> bool:
    """True when git runs and answers that the folder is not a git checkout. False when git answers it is one, or cannot run
    at all: that is the unreadable-input refusal of the reader that asks git, not a root judged as a worktree."""
    answer = invoke(checkout, ("rev-parse", "--git-dir"), environment=None)
    return isinstance(answer, GitResult) and answer.code != 0


def private_folder(checkout: Path) -> Path:
    """The private folder of the checkout's git directory: git's answer for --git-path nwdes (ADR-CORE-003 B1, Amendment 3).
    A lane's private folder lives in its worktree's git directory, so it ends with the lane."""
    answer = git_output(
        checkout,
        ("rev-parse", "--git-path", PRIVATE_GIT_PATH),
        environment=None,
        how="run the command from a checkout that git can read, then run it again",
    )
    if isinstance(answer, Refused):
        defect = answer.defects[0]
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"the private folder of {checkout} cannot be read: {defect.what}",
            why=defect.why,
            how=defect.how,
        )
    return (
        checkout / answer.value.decode("utf-8", "surrogateescape").strip()
    ).resolve()


def numbered_steps(steps: Sequence[str]) -> str:
    """The commands of a remedy on one printed line, numbered 1) 2) 3) in the order to run them; a line break of a value
    prints as one space, so the numbers, not a line break, separate the commands."""
    return " ".join(f"{number}) {step}" for number, step in enumerate(steps, 1))


def _plain_command(*args: str) -> str:
    """The command text of nwexpress arguments, for a caller that renders no interpreter path of its own."""
    return " ".join(["nwexpress", *args])


def _plain_command_in(directory: str, *args: str) -> str:
    """The command text of nwexpress arguments run in a named directory, for a caller that renders no interpreter path."""
    return f"in {directory}: {_plain_command(*args)}"


def _no_refused_call(lane: Path) -> Sequence[str]:
    """The refused call run at a lane, for a caller that names no call: an empty call."""
    del lane
    return ()


@dataclass(frozen=True)
class RunIdentity:
    """The run a command names: its feature and its repository. The clone root and the workspace folder are read from
    the configuration at their first use and kept (ADR-CORE-003 P12): nothing is read when the identity is made.

    The repository walk is made once, by locations, and both configuration reads of a command go through it. render
    prints one nwexpress command line and refused_call gives the arguments of the refused call run at a lane; a
    remedy is built from them, so the printed steps are the commands the caller would run.
    """

    feature: str
    repo: Path
    home: Path
    named_repo: bool
    is_prefeature: Callable[[Path, str, str, CheckoutReads, HeadRead | None], bool]
    relative_document: Callable[[Path, Path, str, str, ConfigurationLocations], str]
    render: Callable[..., str] = _plain_command
    render_in: Callable[..., str] = _plain_command_in
    refused_call: Callable[[Path], Sequence[str]] = _no_refused_call
    guarded: bool = False

    @cached_property
    def locations(self) -> ConfigurationLocations:
        """The repository walk of the run, made at its first use."""
        return ConfigurationLocations.of(self.repo, home=self.home)

    def lane_remedy(self, checkout: str, lane: str) -> str:
        """The remedy printed for a root without a run: its commands, numbered in the order to run them. Each command is one
        plain nwexpress line with no shell syntax. Open the lane of the feature in the checkout; initialize its run from the
        lane, the directory the step names as data (init reads its clone root from the current directory, ADR-CORE-003 D12),
        with --repo-root naming the checkout; then run the refused call at the lane."""
        opened = self.render(
            "lane",
            "open",
            "--feature",
            self.feature,
            "--repo-root",
            checkout,
            "--base",
            "HEAD",
        )
        initialized = self.render_in(
            lane, "init", "--feature", self.feature, "--repo-root", checkout
        )
        retried = self.render(*self.refused_call(Path(lane)))
        return numbered_steps((opened, initialized, retried))

    @cached_property
    def lane(self) -> Path:
        """The lane folder R/<lanes.root>/F of the repository."""
        try:
            lanes_root = configured_lanes_root(self.repo, self.home)
        except Refusal as refused:
            raise _unlocatable(self.feature, refused, "lanes.root") from refused
        return self.repo / lanes_root / self.feature

    @cached_property
    def root(self) -> Path:
        """The clone root of the run, resolved from the base's own per-command answers (see _root_from)."""
        return self._root_from(lambda: self.prefeature_run_lane, lambda: self.repo_head)

    def _root_from(
        self,
        lane_of: Callable[[], Path | None],
        head_of: Callable[[], HeadRead | None],
    ) -> Path:
        """The clone root of the run: the repository itself when none is named, else the lane folder when it exists, else the
        repository when it is the pre-feature copy of a live lane run or the run record is anchored there, else a refusal. A named
        folder git does not read as a checkout is refused as a root that may be the primary checkout. A closed lane keeps no
        run (ADR-CORE-003 Amendment 3, C2): nothing of it is read again, not even from the trunk."""
        if not self.named_repo:
            return self.repo
        if self.lane.is_dir():
            return self.lane
        if lane_of() is not None:
            return self.repo
        if self._refuses_checkout(self.repo):
            raise unreadable_root_refusal(
                str(self.repo.resolve()),
                self.lane_remedy("<checkout>", f"<checkout>/lanes/{self.feature}"),
            )
        if self._anchored_with(head_of):
            return self.repo
        recorded = self._recorded_top_elsewhere_with(head_of)
        if recorded is not None:
            raise Refusal(
                refusal_id=RefusalId.POLICY_REFUSED,
                what=f"the root {self.repo} is not {recorded}, the clone that init took the pre-feature tree from",
                why="the probes judge the change against the tree init recorded; a root swapped after init would judge it against another repository and write records into a clone init never saw",
                how=self.render(*self.refused_call(Path(recorded))),
            )
        live = self.primary_lane
        if live is not None:
            raise Refusal(
                refusal_id=RefusalId.DANGLING_REFERENCE,
                what=(
                    f"no run of feature {self.feature!r} can be located in repository {self.repo}: its lane folder "
                    f"{self.lane} does not exist, so the repository holds no run record of the feature"
                ),
                why=(
                    "the run record lives in the private folder of its lane and ends with the lane (ADR-CORE-003 Amendment 3, "
                    "C2); nothing of a closed lane is read again, not even from the trunk. The lane of this feature in the "
                    "primary checkout holds the run, so the refused command runs there"
                ),
                how=self.render(*self.refused_call(live)),
            )
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=(
                f"no run of feature {self.feature!r} can be located in repository {self.repo}: its lane folder "
                f"{self.lane} does not exist, so the repository holds no run record of the feature"
            ),
            why=(
                "the run record lives in the private folder of its lane and ends with the lane (ADR-CORE-003 Amendment 3, "
                "C2); nothing of a closed lane is read again, not even from the trunk. What remains of a closed lane is the "
                "commit messages and the decision documents on the trunk (Amendment 3, C3)"
            ),
            how=self.lane_remedy(str(self.repo), str(self.lane)),
        )

    @cached_property
    def reads(self) -> CheckoutReads:
        """The facts this command reads about its checkouts, each asked once (t-1142, round 5). HEAD and the branch are not
        held here; they are read once as a value (repo_head) and passed on (t-1158)."""
        return CheckoutReads(PRIVATE_GIT_PATH)

    @property
    def repo_head(self) -> HeadRead | None:
        """The HEAD answers of the named checkout for the pre-feature decision. A guarded verb (pinned by pin_guarded) reads
        git on every access, so no read after a change sees a held answer (t-1158). A non-guarded verb keeps the base's
        per-command answer, unchanged."""
        if self.guarded:
            return self._read_repo_head()
        return self._cached_repo_head

    @cached_property
    def _cached_repo_head(self) -> HeadRead | None:
        return self._read_repo_head()

    def _read_repo_head(self) -> HeadRead | None:
        """The HEAD answers of the named checkout, asked of git now, or None when the checkout is not a linked worktree
        (the decision then reads no HEAD, as the base did)."""
        try:
            top = self.reads.toplevel(self.repo)
            if top is None or not self.reads.linked(top):
                return None
        except GitHooksError:
            return None
        return read_head(top)

    @cached_property
    def common_directory(self) -> Path | None:
        """The common git directory of the named checkout, asked once per run: primary_lane and prefeature_run_lane both
        read it, and git answers the same question the same way within one command (t-1142)."""
        return self.reads.common(self.repo)

    @cached_property
    def primary_lane(self) -> Path | None:
        """The lane folder of this feature in the primary checkout of the named repository, when the named checkout is a linked
        worktree whose primary holds that lane: the run lives there, so the command runs there. None otherwise."""
        if not self.named_repo:
            return None
        common = self.common_directory
        if common is None:
            return None
        primary = common.parent
        try:
            lanes_root = configured_lanes_root(primary, self.home)
        except Refusal:
            return None
        lane = primary / lanes_root / self.feature
        return lane if lane.is_dir() else None

    @cached_property
    def prefeature_run_lane(self) -> Path | None:
        return self._prefeature_lane(lambda: self.repo_head)

    def _prefeature_lane(self, head_of: Callable[[], HeadRead | None]) -> Path | None:
        """The lane folder of the live run this named repository is the pre-feature copy of, or None.

        A probe makes its pre-feature copy as a linked worktree at the base commit (prefeature_worktree). The copy holds no
        run record: the record lives in the private folder of the lane, and the copy's common git directory names the primary
        checkout whose lane folder for the feature holds it. The record judges the copy by the anchor and base it recorded at
        init (is_prefeature_root), so a copy of another run is not located here."""
        if not self.named_repo:
            return None
        common = self.common_directory
        if common is None:
            return None
        primary = common.parent
        try:
            lanes_root = configured_lanes_root(primary, self.home)
        except Refusal:
            return None
        lane = primary / lanes_root / self.feature
        if not lane.is_dir():
            return None
        state = self.state_under(lane)
        workspace = Workspace(state, state, state)
        if not workspace.is_initialized():
            return None
        baseline = BaselineStore(workspace).read()
        if baseline.top is None or baseline.sha is None:
            return None
        if self.is_prefeature(
            self.repo,
            str(Path(baseline.top).resolve()),
            baseline.sha,
            self.reads,
            head_of(),
        ):
            return lane
        return None

    def lane_facts(self) -> LaneFacts | None:
        """The facts the lane-checkout rule reads: the checkout named and the live lane. None when the run has no live lane
        of the named checkout, since the resolution, not the lane rule, decides that run."""
        if not self.named_repo or not self.lane.is_dir():
            return None
        return LaneFacts(repo=str(self.repo), lane=str(self.lane))

    def _recorded_baseline(self) -> Baseline | None:
        """The baseline the workspace of this run records in the repository, or None when the repository holds no initialized
        workspace of the run. It reads the run record alone (the initialized check and the baseline), so the decision folder is
        not placed."""
        if not self.repo.is_dir():
            return None
        state = self.state_under(self.repo)
        workspace = Workspace(state, state, state)
        if not workspace.is_initialized():
            return None
        return BaselineStore(workspace).read()

    def _anchored_with(self, head_of: Callable[[], HeadRead | None]) -> bool:
        """The base's anchor rule (require_delivery_root, infrastructure/cli.py:956): the workspace of the run is initialized
        and recorded the repository top R where init ran. This reads the workspace, the one branch of the resolution that does."""
        baseline = self._recorded_baseline()
        return baseline is not None and self._anchors_with(baseline, head_of)

    def _recorded_top_elsewhere_with(
        self, head_of: Callable[[], HeadRead | None]
    ) -> str | None:
        """The top the run's workspace records in this repository when that top is another repository and this repository is
        not its pre-feature copy; None when no workspace is recorded here or the root is anchored here."""
        baseline = self._recorded_baseline()
        if baseline is None or self._anchors_with(baseline, head_of):
            return None
        return baseline.top

    def _anchors_with(
        self, baseline: Baseline, head_of: Callable[[], HeadRead | None]
    ) -> bool:
        top = baseline.top
        # No recorded top (a workspace initialized before baselines, or in a repository with no commit) makes the root
        # itself the anchor in effect, as base's require_delivery_root does (domain/delivery_root.py, anchor_in_effect).
        if top is None or Path(top).resolve() == self.repo:
            return True
        # The workspace's own pre-feature copy (a linked worktree of the anchor's repository at the base commit) is the anchor's run.
        return baseline.sha is not None and self.is_prefeature(
            self.repo,
            str(Path(top).resolve()),
            baseline.sha,
            self.reads,
            head_of(),
        )

    def state_under(self, root: Path) -> Path:
        """The run record folder of the run under the checkout root: the feature's folder under the nwexpress child of the
        checkout's private folder (ADR-CORE-003 Amendment 3, C1 as amended by Main: one folder per feature). The child's name
        comes from the location rows; the private folder is git's answer. The folder holds the record, the locks, the kit,
        the output and the probe trees, and ends with the lane."""
        return self._private_folder_of(root).joinpath(
            *LOCATIONS.segments("git.private.nwexpress"), self.feature
        )

    @cached_property
    def _private_folders(self) -> dict[str, Path]:
        """The git private folder of each checkout this run asks about, read from git once per checkout. Git's answer
        cannot change while the verb runs, so a second question about the same checkout is not a second git call (t-1142)."""
        return {}

    def _refuses_checkout(self, checkout: Path) -> bool:
        """True when git answers that the folder is not a git checkout. The command's grouped checkout facts decide it when
        git answers them; otherwise the question of _git_refuses_checkout is asked, which keeps its base answer."""
        if self.reads.facts(checkout) is not None:
            return False
        return _git_refuses_checkout(checkout)

    def _private_folder_of(self, root: Path) -> Path:
        folders = self._private_folders
        key = str(root)
        if key not in folders:
            facts = self.reads.facts(root)
            folders[key] = (
                private_folder(root)
                if facts is None
                else (root / facts.private.strip()).resolve()
            )
        return folders[key]

    def decision_under(self, root: Path) -> Path:
        """The decision folder of the run under root: the nwexpress child of the feature folder, which holds REQUEST
        (ADR-CORE-003 Amendment 3, C1). The folder comes from the location rows through the rule that places the documents."""
        relative = self.relative_document(
            root, self.home, self.feature, "request", self.locations
        )
        return root / PurePosixPath(relative).parent

    @cached_property
    def record_root(self) -> Path:
        """The checkout whose private folder holds the run record: the run's lane. A pre-feature copy of the run judges its
        own tree (root) and keeps the record in the lane, so the lane's record is never taken for the copy's."""
        run_lane = self.prefeature_run_lane
        return self.root if run_lane is None else run_lane

    def pin_guarded(self) -> HeadRead | None:
        """Resolves the root and the record root of a guarded verb from HEAD answers read once, at the start of its dispatch, and
        pins both paths on this identity (t-1158). The identity keeps the two paths, not the answers: the answers are read by
        the first decision that needs them and returned to the caller as a value. From here on repo_head reads git on each
        access, so a read after a change sees it, and no derived root or record root is read again from it."""
        read: list[HeadRead | None] = []

        def head_of() -> HeadRead | None:
            if not read:
                read.append(self._read_repo_head())
            return read[0]

        lane = self._prefeature_lane(head_of)
        root = self._root_from(lambda: lane, head_of)
        self.__dict__["prefeature_run_lane"] = lane
        self.__dict__["root"] = root
        self.__dict__["record_root"] = root if lane is None else lane
        object.__setattr__(self, "guarded", True)
        return read[0] if read else None

    @cached_property
    def state(self) -> Path:
        """The run record folder of the run: the lane's private folder for the feature."""
        return self.state_under(self.record_root)

    @cached_property
    def decision(self) -> Path:
        """The decision folder of the run: the lane's feature folder."""
        return self.decision_under(self.record_root)

    def open_workspace(self) -> Workspace:
        """The run's workspace: its run record folder (also its directory: locks, kit, output, probes) and its decision folder."""
        return Workspace(self.state, self.state, self.decision)


def run_flags(repo_root_help: str) -> tuple[ArgumentSpec, ...]:
    """The two declared flags that name a run in every workspace verb (no --workspace, no --root): --feature and --repo-root."""
    return (
        ArgumentSpec(
            ("--feature",),
            help="the feature of the run: its run record is <checkout>/.git/nwdes/nwexpress/<feature>",
        ),
        ArgumentSpec(("--repo-root",), help=repo_root_help),
    )


def resolve_run(  # noqa: PLR0913, PLR0917 - each argument is one declared input: the run's names, home and the three callers' hooks
    feature: str | None,
    repo_root: str | None,
    home: Path,
    render: Callable[..., str] = _plain_command,
    render_in: Callable[..., str] = _plain_command_in,
    refused_call: Callable[[Path], Sequence[str]] = _no_refused_call,
    *,
    is_prefeature: Callable[[Path, str, str, CheckoutReads, HeadRead | None], bool],
    relative_document: Callable[[Path, Path, str, str, ConfigurationLocations], str],
) -> RunIdentity:
    """The run named by --feature and --repo-root. No configuration is read here: the values are read when they are used."""
    if not feature:
        raise Refusal(
            refusal_id=RefusalId.MISSING_FACT,
            what="no feature given",
            why="every command identifies its run by its feature; the workspace is the folder of that feature under the cache folder",
            how="nwexpress status --feature <feature> --repo-root <repository root>",
        )
    repo = Path(repo_root).resolve() if repo_root is not None else Path.cwd().resolve()
    return RunIdentity(
        feature=feature,
        repo=repo,
        home=home,
        named_repo=repo_root is not None,
        is_prefeature=is_prefeature,
        relative_document=relative_document,
        render=render,
        render_in=render_in,
        refused_call=refused_call,
    )
