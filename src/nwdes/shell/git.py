"""Lane observations of the repository's git state, read through the nwcore git port."""

import re
from pathlib import Path
from typing import Any

from nwcore.adapters.git_query import git_read
from nwcore.domain.documents.adr.added_adrs import added_adrs
from nwcore.domain.documents.adr.filename import parse_adr_filename
from nwcore.domain.documents.adr.read_register import read_adr
from nwcore.domain.lane.lanes_root import configured_lanes_root
from nwcore.domain.lane.placement import LanePlacementRefused
from nwcore.domain.location.document_folder import document_folder, from_mapping
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX
from nwcore.lane.branch_name import branch_valid
from nwcore.lane.commit_identity import commit_valid
from nwcore.ports.git_failed import GitFailed
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built
from nwdes import documents, handoff
from nwdes.configuration import keys
from nwdes.configuration.locations import LOCATIONS
from nwdes.lanes import placed_relative
from nwdes.shell.ports import Unreadable


def _available(value):
    return not isinstance(value, UnavailableInput)


class _Inspection:
    def __init__(self, root, observed):
        self.root = root
        self.observed = observed
        self.failures = []

    def unavailable(self, step, reason):
        self.failures.append(Unreadable(step, reason))
        return UnavailableInput(
            Defect(
                "InputUnreadable: " + step,
                reason,
                "Make this git query available before retrying the lane verb.",
            )
        )

    def query(self, *arguments, allowed=(0,), cwd=None, strip=True):
        step = "git " + " ".join(arguments)
        read = git_read(cwd or self.root, arguments, environment=None, allowed=allowed)
        if isinstance(read, GitFailed):
            return self.unavailable(step, read.reason)
        if read.code:
            return None
        text = read.stdout.decode("utf-8", "surrogateescape")
        return text.removesuffix("\n") if strip else text

    def tree_entries(self, tree, directory):
        listing = self.query("ls-tree", "-r", "-z", tree, "--", directory, strip=False)
        if not _available(listing):
            return listing
        return {
            name: metadata.split()[2]
            for row in listing.split("\x00")
            if row
            for metadata, name in (row.split("\t", 1),)
            if parse_adr_filename(documents.ADR_SPECS, name.rsplit("/", 1)[-1])
            is not None
        }

    def tree_files(self, entries):
        if not _available(entries):
            return entries
        files = {}
        for name, identity in entries.items():
            data = self.query("cat-file", "blob", identity, strip=False)
            files[name] = (
                data.encode("utf-8", "surrogateescape") if _available(data) else data
            )
        return files

    def integrate(self, flags):
        observed = self.observed
        observed["head"] = self.query("symbolic-ref", "-q", "HEAD", allowed=(0, 1))
        observed["rootstatus"] = _status_entries(
            self.query(
                "status", "--porcelain", "-z", "--untracked-files=all", strip=False
            )
        )
        if commit_valid(flags.get("candidate")) is True:
            observed["candidate"] = self.query(
                "rev-parse",
                "--verify",
                "-q",
                flags["candidate"] + "^{commit}",
                allowed=(0, 1),
            )
        candidate = observed.get("candidate")
        if (
            commit_valid(flags.get("expected")) is True
            and candidate is not None
            and _available(candidate)
        ):
            answer = self.query(
                "merge-base",
                "--is-ancestor",
                flags["expected"],
                candidate,
                allowed=(0, 1),
            )
            observed["descends"] = answer is not None if _available(answer) else answer

    def worktree(self, feature, verb, config, path):
        observed = self.observed
        listing = self.query("worktree", "list", "--porcelain", "-z", strip=False)
        if not _available(listing):
            observed["lane"] = listing
            return
        lane_branch = _branch_at(listing, path)
        name = lane_branch if lane_branch is not None else LANE_BRANCH_PREFIX + feature
        branch = self.query(
            "rev-parse", "--verify", "-q", "refs/heads/" + name, allowed=(0, 1)
        )
        if not _available(branch):
            observed["lane"] = branch
            return
        worktree = lane_branch is not None
        try:
            present = path.exists() or path.is_symlink()
        except OSError as error:
            observed["lane"] = self.unavailable(str(path), str(error))
            return
        observed["lane_branch"] = name
        observed["lane"] = {
            "path": "worktree" if worktree else "other" if present else None,
            "branch": branch,
        }
        if worktree and verb in ("compose", "integrate"):
            observed["status"] = _status_entries(
                self.query(
                    "status",
                    "--porcelain",
                    "-z",
                    "--untracked-files=all",
                    *(("--ignored",) if verb == "integrate" else ()),
                    cwd=str(path),
                    strip=False,
                )
            )
        trunk = observed.get("trunk")
        candidate = observed.get("candidate")
        if (
            verb == "integrate"
            and branch is not None
            and candidate is not None
            and _available(candidate)
        ):
            answer = self.query(
                "merge-base", "--is-ancestor", branch, candidate, allowed=(0, 1)
            )
            observed["lane_in_candidate"] = (
                answer is not None if _available(answer) else answer
            )
        if (
            worktree
            and verb in ("compose", "rekey")
            and trunk is not None
            and _available(trunk)
        ):
            self.composition(verb, branch, trunk, config)

    def composition(self, verb, tip, trunk, config):
        observed = self.observed
        base = self.query("merge-base", trunk, tip)
        observed["base"] = base
        directory = config.get(
            keys.ADR_DIRECTORY, document_folder(LOCATIONS, "adr", from_mapping(config))
        )
        if isinstance(directory, str):
            trunk_entries = (
                self.tree_entries(trunk, directory) if verb == "rekey" else None
            )
            trunk_files = self.tree_files(trunk_entries) if verb == "rekey" else None
            if _available(base):
                base_entries = self.tree_entries(base, directory)
                if _available(base_entries):
                    if verb != "rekey":
                        trunk_entries = self.tree_entries(trunk, directory)
                    lane_entries = self.tree_entries(tip, directory)
                    sides: dict[str, Any] = {}
                    for side, entries in (
                        ("trunk", trunk_entries),
                        ("lane", lane_entries),
                    ):
                        if _available(entries):
                            if side == "trunk" and verb == "rekey":
                                files = {
                                    name: data
                                    for name, data in trunk_files.items()
                                    if name not in base_entries
                                }
                            else:
                                files = self.tree_files(
                                    {
                                        name: identity
                                        for name, identity in entries.items()
                                        if name not in base_entries
                                    }
                                )
                            sides[side] = added_adrs(
                                documents.ADR_SPECS, base_entries, files
                            )
                        else:
                            sides[side] = entries
                    observed["adds"] = sides
                else:
                    observed["adds"] = base_entries
            if verb == "rekey":
                observed["trunk_register"] = (
                    tuple(
                        entry
                        for name, data in trunk_files.items()
                        for entry in (
                            read_adr(
                                documents.ADR_SPECS, {name.rsplit("/", 1)[-1]: data}
                            ).value
                            if _available(data)
                            else (data,)
                        )
                    )
                    if _available(trunk_files)
                    else trunk_files
                )
        if verb == "compose":
            self.merged(tip, trunk, directory)

    def merged(self, tip, trunk, directory):
        from nwcore.git.failure import failure_text
        from nwcore.git.git_run import GitNotRun, GitTimedOut, GitUnstarted
        from nwcore.git.invoke import invoke

        result = invoke(
            self.root,
            ("merge-tree", "--write-tree", "--name-only", "-z", tip, trunk),
            environment=None,
        )
        if isinstance(result, GitNotRun) or result.code not in (0, 1):
            if isinstance(result, GitUnstarted):
                reason = result.reason
            elif isinstance(result, GitTimedOut):
                reason = failure_text(result)
            else:
                reason = result.stderr.decode("utf-8", "replace")
            self.observed["merge"] = self.unavailable(
                "git merge-tree --write-tree", reason
            )
            return
        records = result.stdout.decode("utf-8", "surrogateescape").split("\x00")
        tree = records[0]
        paths = records[1 : records.index("", 1)] if result.code else ()
        merged = {"conflicts": tuple(paths)}
        if isinstance(directory, str):
            entries = self.tree_entries(tree, directory)
            if _available(entries):
                keys = {}
                for name in entries:
                    key = parse_adr_filename(
                        documents.ADR_SPECS, name.rsplit("/", 1)[-1]
                    )
                    keys.setdefault(key.text, []).append(name)
                merged["adr"] = keys
            else:
                merged["adr"] = entries
        self.observed["merge"] = merged


def _counted_listings(base, trunk):
    """The worktree and branch facts the open limit counts lanes from, or None when git could not list them (the admission
    refuses that open, naming the listing it could not read)."""
    from nwcore.adapters.lane import worktree_git
    from nwcore.domain.lane.git_hooks_error import GitHooksError

    try:
        return worktree_git.counted_lane_facts(Path(base), trunk)
    except GitHooksError:
        return None


def observe_lane(root, feature, verb, config, flags):
    from nwcore.git.git_run import GitResult
    from nwcore.git.invoke import invoke

    observed = {"config": config}
    version = invoke(
        root if root and Path(root).is_dir() else None,
        ("--version",),
        environment=None,
    )
    match = (
        re.search(rb"git version (\d+)\.(\d+)", version.stdout)
        if isinstance(version, GitResult) and version.code == 0
        else None
    )
    observed["git"] = tuple(map(int, match.groups())) if match else None
    if observed["git"] is None or observed["git"] < (2, 38) or root is None:
        return observed, ()
    if not Path(root).is_dir():
        observed["toplevel"] = False
        return observed, ()
    inspection = _Inspection(root, observed)
    top = inspection.query("rev-parse", "--show-toplevel", allowed=(0, 128))
    common = (
        inspection.query("rev-parse", "--git-common-dir", allowed=(0, 128))
        if top is not None and _available(top)
        else top
    )
    if not _available(top) or not _available(common):
        observed["toplevel"] = top if not _available(top) else common
        return observed, tuple(inspection.failures)
    try:
        base = Path(root).resolve()
        observed["toplevel"] = bool(
            top is not None
            and Path(top).resolve() == base
            and common is not None
            and (base / common).resolve() == (base / ".git").resolve()
            and (base / ".git").is_dir()
        )
    except (OSError, RuntimeError) as error:
        observed["toplevel"] = UnavailableInput(
            Defect(
                "LaneOutsideProject: --repo-root",
                str(error),
                "Supply a resolvable main worktree root.",
            )
        )
        return observed, tuple(inspection.failures)
    if not observed["toplevel"]:
        return observed, tuple(inspection.failures)
    trunk = config.get(keys.LANES_TRUNK)
    if branch_valid(trunk) is True:
        observed["trunk"] = inspection.query(
            "rev-parse", "--verify", "-q", "refs/heads/" + trunk, allowed=(0, 1)
        )
        if verb == "open" and observed["trunk"]:
            observed["counted"] = _counted_listings(base, trunk)
    scope = handoff.build_scope("Feature", feature)
    path = None
    if isinstance(scope, Built):
        lanes_root = configured_lanes_root(dict(config))
        try:
            relative = placed_relative(lanes_root, feature)
            parent = (base / relative.rsplit("/", 1)[0]).resolve()
            path = (base / relative).resolve()
            observed["lane_outside"] = not parent.is_relative_to(
                base
            ) or not path.is_relative_to(base)
        except LanePlacementRefused as error:
            observed["lane_outside"] = UnavailableInput(
                Defect("LaneOutsideProject: lanes.root", error.what, error.how)
            )
        except (OSError, RuntimeError) as error:
            observed["lane_outside"] = UnavailableInput(
                Defect(
                    "LaneOutsideProject: " + str(lanes_root) + "/" + feature,
                    str(error),
                    "Use a lane path without cyclic or unreadable symlinks.",
                )
            )
    if verb == "integrate":
        inspection.integrate(flags)
        from nwcore.adapters.lane.rebuildable_rules import builtin_rules

        observed["rebuildable"] = builtin_rules()
    if path is not None and observed.get("lane_outside") is False:
        inspection.worktree(feature, verb, config, path)
        if (
            verb == "open"
            and not flags.get("configuration_defects")
            and isinstance(observed.get("lane"), dict)
            and observed["lane"].get("path") is None
        ):
            _storage(observed, base, path, _threshold_flag(flags.get("min_free_gib")))
    if verb == "integrate":
        observed["removal"] = _removal_facts(observed, path)
    return observed, tuple(inspection.failures)


def _removal_facts(observed, path):
    """The facts of the lane worktree read through the shared removal rule of nwcore, judged against the candidate commit
    that will become the trunk. None when the lane is not a worktree or no candidate names a commit; a worktree git cannot
    read is an observation defect, because the lane cannot then be proven removable."""
    from nwcore.adapters.lane.lane_removal import read_facts
    from nwcore.domain.lane.git_hooks_error import GitHooksError

    lane = observed.get("lane")
    candidate = observed.get("candidate")
    if (
        path is None
        or not isinstance(lane, dict)
        or lane.get("path") != "worktree"
        or not isinstance(candidate, str)
    ):
        return None
    try:
        return read_facts(path, candidate, observed["lane_branch"])
    except GitHooksError as error:
        return UnavailableInput(
            Defect(
                "LaneRemovalFacts: " + str(path),
                str(error),
                "Make the lane worktree readable (git -C LANE status must succeed), then run this command again.",
            )
        )


def _threshold_flag(text):
    """The --min-free-gib value as a whole number, or the text as given when it is not one: the policy refuses that text."""
    if text is None:
        return None
    try:
        return int(text)
    except (TypeError, ValueError):
        return text


def _storage(observed, base, target, min_free_gib):
    """The storage facts of a lane open: the policy, the volume of the folder it would make, and the free bytes. The command's
    threshold, when its flag gives one, wins over the configuration. A settings file that cannot be used becomes the defect of the open."""
    from nwcore.adapters.storage.settings_reader import read_storage_policy
    from nwcore.domain.storage.refusal import StorageSettingsRefused
    from nwcore.lane.open.system_ports import read_free_bytes, read_volume
    from nwdes.configuration.retired_storage_keys import RETIRED_STORAGE_KEYS

    try:
        policy = read_storage_policy(
            base, Path.home(), RETIRED_STORAGE_KEYS, min_free_gib
        )
    except StorageSettingsRefused as refusal:
        observed["storage_settings"] = Defect(refusal.what, refusal.why, refusal.how)
        return
    observed["storage_policy"] = policy
    observed["storage"] = read_volume(base, target, policy)
    observed["free_bytes"] = read_free_bytes(target)


def _branch_at(listing, path):
    """The branch the worktree at path holds in git's worktree listing, or None when no worktree of the listing has path."""
    for block in listing.split("\x00\x00"):
        fields = block.split("\x00")
        if "worktree " + str(path) in fields:
            for field in fields:
                if field.startswith("branch refs/heads/"):
                    return field[len("branch refs/heads/") :]
    return None


def _status_entries(raw):
    if not _available(raw):
        return raw
    records = iter(raw.split("\x00"))
    entries = []
    for record in records:
        if not record:
            continue
        code, path = record[:2], record[3:]
        entries.append((code, path))
        if "R" in code or "C" in code:
            next(records, None)
    return tuple(entries)
