#!/usr/bin/env python3
"""nwboard: the todo, the deliveries and the WIP limits of the project the command runs in.

Standard library and the shipped nWave packages only.

Usage:
    nwboard todo list [--done] [--filter Q]
    nwboard todo add --phase P "text" [--status S]
    nwboard todo backlog|ready|start|block|integrate|done ID [--note N]
    nwboard todo tag ID tonight|later|none
    nwboard todo epic ID VALUE   # an empty VALUE clears the epic
    nwboard todo board   # the board JSON: columns, lanes, cards, release, delivery counts
    nwboard todo sync   # reconcile the deliveries now and print what moved; a timer or an external board calls it
    nwboard todo plan   # what the delivery reconcile would move, and why; writes nothing
    nwboard todo plan --candidate   # the release candidate as text for the release notes; writes nothing
    nwboard todo migrate --releases   # one-time: clear release numbers from the phase and epic
    nwboard todo migrate   # one-time: move the first vocabulary's items
    nwboard todo retag-from-notes
    nwboard todo rm ID
    nwboard todo import FILE|-   # replace all items from a JSON list
    nwboard todo export-backlog DIR   # Backlog.md task files, a regenerated view
    nwboard hygiene   # JSON report: trunk, lanes, branches, stashes, scratch

The todo is the one list of things to do. Its statuses are backlog, ready, doing, blocked,
integrated and done; its epic groups related cards into the lanes of the board JSON, and a
card with no epic sits in the lane Senza epic. A stored file of the first vocabulary is
moved once by `todo migrate`, and every command refuses it until then. The board is drawn
by a separate project (nwave-board) that reads the store read-only; nothing here serves a page.
Backlog.md task files under <home>/kanban, when present, are merged into the todo by every
command and refreshed from it, so a hand edit of those files is still read.
Sources. todo.json under NWBOARD_HOME or <main>/.nwave/board; the Backlog.md task
files under <home>/kanban. Deliveries: the run record of each feature in the private folder of the trunk and of each lane
(the private folder of each lane, child nwexpress/<feature>, read with the REQUEST.md in the feature folder of the same checkout;
each linked to a card by the first line of its REQUEST.md),
and compared with the trunk NWBOARD_TRUNK (default this checkout). Every read derives
the linked cards' status and writes only what changed. A card integrates only on a commit
its own delivery clone holds. nwboard is the only writer of todo.json.

Store lock. Every command that reads or writes the store takes <home>/todo.lock (exclusive,
fcntl.flock) for its whole read-decide-write, so a manual write and a derivation never
interleave. A holder waits at most 1.5 s and is then refused with what, why and how. Without
fcntl (no such module on the platform) those commands refuse and write nothing; `todo plan`
takes no lock and runs anywhere.

Correcting an integrated card. The derivation never moves an integrated card back. The one
hand verb that moves it is `todo backlog ID --note N`, and the derivation applies integrated
again while the delivery's Card line and records still claim the card; remove the Card line
from its REQUEST.md to keep the correction.

"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Final, NamedTuple, NoReturn


try:
    import fcntl
except ImportError:  # platforms without fcntl: the store lock cannot be taken there
    fcntl = None

from nwboard.configuration.locations import LOCATIONS
from nwboard.delivery import (
    CANDIDATE_COMMIT,
    TODO_ID,
    CardState,
    Decision,
    Delivery,
    DeliveryRead,
    Link,
    Problem,
    TrunkCheck,
    candidate_to_check,
    decide,
)
from nwboard.release.containment_cache import ContainmentCache
from nwboard.release.migration import migrate_release_numbers
from nwboard.release.placement import Placement
from nwboard.release.published_tag import PublishedTag
from nwboard.release.release_number import refusal_for, theme_phase
from nwboard.release.release_snapshot import ReleaseSnapshot
from nwboard.release.release_view import ReleaseView
from nwboard.wip_config import WipConfigRefused, read_wip_limits
from nwboard.wip_limits import WIP_SIZES, WipLimits
from nwboard.workspaces import (
    RUN_RECORD_TEXT,
    GitFailed,
    check_trunk,
    commits_between,
    contains_commit,
    delivery_name,
    delivery_repository,
    list_deliveries,
    published_tag_names,
    reachable_from_trunk,
    read_delivery,
    trunk_check,
)
from nwcore.domain.storage.lane_layout import LANE_BRANCH_PREFIX


# ── Constants ───────────────────────────────────────────────────────────────

ACTIVE_BELOW_S: Final = 2 * 3600
IDLE_BELOW_S: Final = 12 * 3600
ROTTING_OVER_S: Final = 36 * 3600
STALE_TODO_AFTER_S: Final = 2 * 3600
DIRTY_SCAN_LIMIT: Final = 200
DEFAULT_TRUNK: Final = "master"


class Status(StrEnum):
    """The stored status of a todo item; each value is its name in todo.json."""

    BACKLOG = "backlog"
    READY = "ready"
    DOING = "doing"
    BLOCKED = "blocked"
    INTEGRATED = "integrated"
    DONE = "done"


TODO_STATUSES: Final = tuple(Status)
TAG_VALUES: Final = ("tonight", "later", "none")
TAG_MARKS: Final = {"tonight": "*", "later": "-", "none": " "}
_NOTE_TAGS: Final = {"STASERA": "tonight", "DOPO": "later"}
_TAG_PREFIX: Final = re.compile(r"^(?P<kw>STASERA|DOPO)(?:\b[\s:\-]*|$)(?P<rest>.*)$")
STATUS_VERBS: Final = {
    "backlog": Status.BACKLOG,
    "ready": Status.READY,
    "start": Status.DOING,
    "block": Status.BLOCKED,
    "integrate": Status.INTEGRATED,
    "done": Status.DONE,
}
BOARD_COLUMN_TITLES: Final = {
    Status.BACKLOG: "Backlog (da raffinare)",
    Status.READY: "Ready",
    Status.DOING: "Doing",
    Status.BLOCKED: "Bloccate",
    Status.INTEGRATED: "Integrate",
    Status.DONE: "Fatte",
}
DEFECT_EPIC: Final = "Difetti"
NO_EPIC_LANE: Final = "Senza epic"
# The only table that names the statuses of the first version: a stored item with one of
# these names is moved once by todo migrate, and the loader refuses it until then.
OLD_STATUS_MOVES: Final = {
    "pending": (Status.BACKLOG, None),
    "in_progress": (Status.DOING, None),
    "waiting_ale": (Status.BLOCKED, None),
    "defect": (Status.BACKLOG, DEFECT_EPIC),
}


class Health(StrEnum):
    ROTTING = "ROTTING"
    ORPHAN = "ORPHAN"
    STALE = "STALE"
    IDLE = "IDLE"
    ACTIVE = "ACTIVE"
    INTEGRATED = "INTEGRATED"


# Worst first. Used for lane sorting and for the summary order.
HEALTH_ORDER: Final = (
    Health.ROTTING,
    Health.ORPHAN,
    Health.STALE,
    Health.IDLE,
    Health.ACTIVE,
    Health.INTEGRATED,
)


# ── Records ─────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class LaneFacts:
    path: str
    branch: str
    under_lanes: bool
    prunable: bool
    ahead: int | None
    behind: int | None
    dirty: int
    opened_ts: float | None
    activity_ts: float | None
    subject: str
    commit_ts: float | None = None


class Verdict(NamedTuple):
    health: Health
    reason: str


@dataclass(frozen=True)
class Lane:
    facts: LaneFacts
    verdict: Verdict


SIZE_LABELS: Final = {"S": "Small", "M": "Medium", "L": "Large"}


@dataclass(frozen=True)
class TodoItem:
    id: str
    phase: str
    text: str
    status: str
    note: str | None
    updated: str
    tag: str = "none"
    who: str | None = None
    added: str = ""
    started_at: str | None = None
    finished_at: str | None = None
    ordinal: int | None = None
    title: str = ""
    size: str = ""
    epic: str | None = None
    delivery: str | None = None
    commit: str | None = None


@dataclass(frozen=True)
class TodoState:
    seq: int
    updated: str | None
    items: tuple[TodoItem, ...]


@dataclass(frozen=True)
class MainRow:
    branch: str
    sha: str
    dirty: int
    trunk: str
    ahead: int | None
    behind: int | None


@dataclass(frozen=True)
class BranchFacts:
    name: str
    ahead: int
    behind: int
    last_ts: float | None
    subject: str


class Branch(NamedTuple):
    facts: BranchFacts
    verdict: Verdict


class TodoError(ValueError):
    """A todo request or todo file the reducer refuses."""


class WorktreeRecord(NamedTuple):
    path: str
    head: str | None
    branch: str
    prunable: bool


class Repo(NamedTuple):
    main: Path
    common: Path


# ── The list view: the todo as plain grouped lines ──────────────────────────

LIST_ORDER: Final = (
    Status.DOING,
    Status.BLOCKED,
    Status.INTEGRATED,
    Status.READY,
    Status.BACKLOG,
    Status.DONE,
)


def list_counts(items: Sequence[TodoItem], show_done: bool) -> str:
    """One count line: doing, integrated when any, blocked, ready, backlog, then done
    or done-hidden."""
    count = Counter(item.status for item in items)
    integrated = (
        [f"integrated {count[Status.INTEGRATED]}"] if count[Status.INTEGRATED] else []
    )
    tail = (
        f"done {count[Status.DONE]}"
        if show_done
        else f"done-hidden {count[Status.DONE]}"
    )
    return "  ".join(
        [
            f"doing {count[Status.DOING]}",
            *integrated,
            f"blocked {count[Status.BLOCKED]}",
            f"ready {count[Status.READY]}",
            f"backlog {count[Status.BACKLOG]}",
            tail,
        ]
    )


def board_order(item: TodoItem) -> tuple[int, str]:
    order = item.ordinal if item.ordinal is not None else derived_ordinal(item)
    return order, item.id


DRAW_SMALL: Final = "small: do it yourself, with the skills of the role loaded"
DRAW_LANE: Final = "open a lane"
DRAW_SIZE: Final = "no size yet: size it first"


def wip_in_lane(state: TodoState) -> dict[str, int]:
    return {
        size: sum(
            item.status == Status.DOING and item.size == size for item in state.items
        )
        for size in WIP_SIZES
    }


def wip_over_lines(state: TodoState, limits: WipLimits) -> list[str]:
    over = [
        f"{size} {count}/{limits.limit_for(size)}"
        for size, count in wip_in_lane(state).items()
        if count > limits.limit_for(size)
    ]
    return (
        [f"WIP over the limit ({', '.join(over)}): move a card out of the lane first"]
        if over
        else []
    )


def _has_free_slot(item: TodoItem, in_lane: dict[str, int], limits: WipLimits) -> bool:
    return not item.size or in_lane[item.size] < limits.limit_for(item.size)


def _pile_top(state: TodoState, status: str, limits: WipLimits) -> TodoItem | None:
    in_lane = wip_in_lane(state)
    return min(
        (
            item
            for item in state.items
            if item.status == status and _has_free_slot(item, in_lane, limits)
        ),
        key=board_order,
        default=None,
    )


def _who_does(item: TodoItem) -> str:
    if item.size == "S":
        return DRAW_SMALL
    return DRAW_LANE if item.size else DRAW_SIZE


def _pile_line(pile: str, top: TodoItem) -> str:
    title = item_title(top)[:60]
    return f"  {pile:<7} {top.id}  {top.size or '-'}  {title}  -> {_who_does(top)}"


def lane_freed_lines(
    before: TodoState, after: TodoState, item_id: str, limits: WipLimits
) -> list[str]:
    """What to draw next once the item has left the lane: the top of Ready among the
    sizes that have a free WIP slot, with who does it. Nothing when the item did not
    leave a lane."""
    was = next((item for item in before.items if item.id == item_id), None)
    now = next((item for item in after.items if item.id == item_id), None)
    if was is None or now is None:
        return []
    if was.status != Status.DOING or now.status == Status.DOING:
        return []
    top = _pile_top(after, Status.READY, limits)
    drawn = [_pile_line("ready", top)] if top is not None else []
    return [
        f"{item_id} left the lane: draw from the top of Ready",
        *(drawn or ["  Ready is empty"]),
    ]


def _matches(text: str, query: str) -> bool:
    return not query or query.lower() in text.lower()


def list_lines(state: TodoState, *, done: bool, query: str) -> list[str]:
    """The plain list: the counts, then one line per item grouped by status in the order
    of LIST_ORDER, each group in board order. Finished items appear only with ``done``;
    the filter matches id, status, text and note."""
    shown = [
        item
        for item in state.items
        if (done or item.status != Status.DONE)
        and _matches(
            " ".join(
                part for part in (item.id, item.status, item.text, item.note) if part
            ),
            query,
        )
    ]
    lines = [list_counts(state.items, done)]
    for status in LIST_ORDER:
        members = sorted(
            (item for item in shown if item.status == status), key=board_order
        )
        for item in members:
            line = (
                f"{item.id}  {item.status}  {item.tag}  {item.size or '-'}  "
                f"{item.phase}: {item_title(item)}"
            )
            if item.note:
                line += f" [{item.note}]"
            lines.append(line)
    return lines


# ── Hygiene report ──────────────────────────────────────────────────────────


@dataclass(frozen=True)
class HygieneFacts:
    """Everything the hygiene report states, gathered from the shell once."""

    now: float
    trunk: str
    trunk_sha: str | None
    ahead: int | None
    behind: int | None
    disk_free: int | None
    mem_available: int | None
    lanes: tuple[Lane, ...]
    lane_sizes: Mapping[str, int | None]
    branches: tuple[Branch, ...]
    archived_branches: int
    stashes: int
    worktrees: int
    scratch: tuple[tuple[str, int | None], ...]


def build_hygiene_report(facts: HygieneFacts) -> dict[str, object]:
    """The JSON-serialisable report from gathered facts; lanes and branches worst first."""
    lanes = [
        {
            "name": lane.facts.branch,
            "path": lane.facts.path,
            "health": lane.verdict.health.value,
            "reason": lane.verdict.reason,
            "dirty": lane.facts.dirty,
            "size_bytes": facts.lane_sizes.get(lane.facts.branch),
        }
        for lane in sort_lanes(facts.lanes)
    ]
    branches = [
        {
            "name": branch.facts.name,
            "health": branch.verdict.health.value,
            "reason": branch.verdict.reason,
            "ahead": branch.facts.ahead,
            "behind": branch.facts.behind,
        }
        for branch in sorted(
            facts.branches, key=lambda branch: HEALTH_ORDER.index(branch.verdict.health)
        )
    ]
    return {
        "now": facts.now,
        "trunk": facts.trunk,
        "trunk_sha": facts.trunk_sha,
        "ahead": facts.ahead,
        "behind": facts.behind,
        "disk_free": facts.disk_free,
        "mem_available": facts.mem_available,
        "lanes": lanes,
        "branches": branches,
        "archived_branches": facts.archived_branches,
        "stashes": facts.stashes,
        "worktrees": facts.worktrees,
        "scratch": [{"path": path, "size_bytes": size} for path, size in facts.scratch],
    }


SCRATCH_DU_TIMEOUT_S: Final = 1800
LANE_DU_TIMEOUT_S: Final = 30


def _du_bytes(path: Path, timeout: float) -> int | None:
    """The size of a directory tree from du -sk, in bytes; None when it fails."""
    try:
        done = subprocess.run(
            ["du", "-sk", str(path)],
            capture_output=True,
            text=True,
            errors="replace",
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    fields = done.stdout.split()
    return int(fields[0]) * 1024 if fields and fields[0].isdigit() else None


def scratch_paths() -> tuple[Path, ...]:
    """The scratch directories whose size the report states."""
    home = Path.home()
    return tuple(
        path
        for path in (
            home.joinpath(*LOCATIONS.segments("home.cache.nwave")),
            home.joinpath(*LOCATIONS.segments("home.configuration")),
        )
        if path.is_dir()
    )


def measure_scratch() -> tuple[tuple[str, int | None], ...]:
    """Each scratch directory with its size; measuring tens of GB takes minutes."""
    return tuple(
        (str(path), _du_bytes(path, SCRATCH_DU_TIMEOUT_S)) for path in scratch_paths()
    )


def hygiene_report(
    repo: Repo, now: float, scratch: tuple[tuple[str, int | None], ...]
) -> dict[str, object]:
    """Gather the board hygiene facts of the repo and build the report from them;
    scratch sizes come from the caller because measuring them is slow."""
    trunk = repository_trunk(repo.main)
    sha = _git(["rev-parse", "--short", trunk], repo.main)
    counts = parse_counts(
        _git(
            ["rev-list", "--left-right", "--count", f"origin/{trunk}...{trunk}"],
            repo.main,
        )
    )
    lanes = [make_lane(facts, now) for facts in _lane_list(repo, trunk)]
    lane_sizes = (
        {
            lane.facts.branch: _du_bytes(Path(lane.facts.path), LANE_DU_TIMEOUT_S)
            for lane in lanes
            if not lane.facts.prunable
        }
        if lanes
        else {}
    )
    main = _main_row(repo, trunk)
    checked_out = {lane.facts.branch for lane in lanes}
    if main is not None:
        checked_out.add(main.branch)
    visible, archived = split_archived(
        drop_checked_out(_branch_facts(repo, trunk), checked_out)
    )
    branches = tuple(Branch(facts, classify_branch(facts, now)) for facts in visible)
    stash_text = _git(["stash", "list"], repo.main)
    worktree_text = _git(["worktree", "list", "--porcelain"], repo.main)
    return build_hygiene_report(
        HygieneFacts(
            now=now,
            trunk=trunk,
            trunk_sha=sha.strip() if sha else None,
            ahead=counts[1] if counts else None,
            behind=counts[0] if counts else None,
            disk_free=_disk_free(),
            mem_available=parse_mem_available(_read_text(Path("/proc/meminfo"))),
            lanes=tuple(lanes),
            lane_sizes=lane_sizes,
            branches=branches,
            archived_branches=archived,
            stashes=len(stash_text.splitlines()) if stash_text is not None else 0,
            worktrees=len(parse_worktrees(worktree_text or "")),
            scratch=scratch,
        )
    )


# ── Pure core: lane health ──────────────────────────────────────────────────


def _age(now: float, stamp: float | None) -> float | None:
    return None if stamp is None else max(0.0, now - stamp)


def _fmt_age(seconds: float) -> str:
    if seconds < 3600:
        return f"{int(seconds // 60)}m"
    if seconds < 86400:
        return f"{int(seconds // 3600)}h"
    return f"{int(seconds // 86400)}d"


def has_own_commits(commit_ts: float | None, opened_ts: float | None) -> bool:
    """True when the tip commit was made after the lane was opened.

    A freshly opened lane points at a commit that predates its worktree, so
    'ahead 0 and clean' alone cannot tell an integrated lane from an empty one.
    """
    return commit_ts is not None and opened_ts is not None and commit_ts > opened_ts


def lane_activity(
    commit_ts: float | None, dirty_mtimes: Iterable[float], opened_ts: float | None
) -> float | None:
    """Newest of the lane's own commit, its dirty files and its opening.

    The opening is a floor: a lane was not active before it existed. A tip
    commit that predates the opening belongs to the trunk, not to the lane.
    """
    own = commit_ts if has_own_commits(commit_ts, opened_ts) else None
    stamps = [s for s in (own, *dirty_mtimes, opened_ts) if s is not None]
    return max(stamps, default=None)


def lane_subject(
    tip_subject: str, commit_ts: float | None, opened_ts: float | None
) -> str:
    """The tip's subject, or the explicit absence when the tip is the trunk's."""
    if opened_ts is None or has_own_commits(commit_ts, opened_ts):
        return tip_subject
    return "no commits of its own"


def _empty_verdict(opened_age: float | None) -> Verdict:
    """Ahead 0, clean, no commits of its own: judged by how long it has been open."""
    if opened_age is None:
        return Verdict(Health.STALE, "no timestamps")
    if opened_age > ROTTING_OVER_S:
        return Verdict(Health.ROTTING, "empty and old")
    note = "opened, no commits yet"
    if opened_age < ACTIVE_BELOW_S:
        return Verdict(Health.ACTIVE, note)
    if opened_age < IDLE_BELOW_S:
        return Verdict(Health.IDLE, note)
    return Verdict(Health.STALE, note)


def classify_lane(facts: LaneFacts, now: float) -> Verdict:
    """Classify one worktree. Precedence: orphan, integrated or empty, rotting, activity."""
    opened_age = _age(now, facts.opened_ts)
    activity_age = _age(now, facts.activity_ts)
    if activity_age is None:
        activity_age = opened_age
    if not facts.under_lanes:
        return Verdict(Health.ORPHAN, "outside lanes/: not a board lane")
    if facts.prunable:
        return Verdict(Health.ORPHAN, "prunable: worktree directory is gone")
    if facts.ahead == 0 and facts.dirty == 0:
        if has_own_commits(facts.commit_ts, facts.opened_ts):
            return Verdict(Health.INTEGRATED, "ahead 0 and clean: ready to remove")
        return _empty_verdict(opened_age)
    if opened_age is not None and opened_age > ROTTING_OVER_S:
        return Verdict(
            Health.ROTTING,
            f"opened {_fmt_age(opened_age)} ago and not integrated (limit 36h)",
        )
    if activity_age is None:
        return Verdict(Health.STALE, "no timestamps")
    quiet = f"last activity {_fmt_age(activity_age)} ago"
    if activity_age < ACTIVE_BELOW_S:
        return Verdict(Health.ACTIVE, quiet)
    if activity_age < IDLE_BELOW_S:
        return Verdict(Health.IDLE, quiet)
    return Verdict(Health.STALE, quiet)


def make_lane(facts: LaneFacts, now: float) -> Lane:
    return Lane(facts=facts, verdict=classify_lane(facts, now))


def sort_lanes(lanes: Iterable[Lane]) -> list[Lane]:
    return sorted(lanes, key=lambda lane: HEALTH_ORDER.index(lane.verdict.health))


def classify_branch(facts: BranchFacts, now: float) -> Verdict:
    """Health of a local branch. Nothing ahead of trunk means nothing left unmerged."""
    if facts.ahead == 0:
        return Verdict(Health.INTEGRATED, "fully merged into trunk")
    age = _age(now, facts.last_ts)
    if age is None:
        return Verdict(Health.STALE, "no commit time")
    quiet = f"not merged, last commit {_fmt_age(age)} ago"
    if age > ROTTING_OVER_S:
        return Verdict(Health.ROTTING, f"{quiet} (limit 36h)")
    if age < ACTIVE_BELOW_S:
        return Verdict(Health.ACTIVE, quiet)
    if age < IDLE_BELOW_S:
        return Verdict(Health.IDLE, quiet)
    return Verdict(Health.STALE, quiet)


def split_archived(branches: Iterable[BranchFacts]) -> tuple[list[BranchFacts], int]:
    """archive/ branches are kept on purpose: counted, never classified."""
    visible: list[BranchFacts] = []
    archived = 0
    for branch in branches:
        if branch.name.startswith("archive/"):
            archived += 1
        else:
            visible.append(branch)
    return visible, archived


def drop_checked_out(
    branches: Iterable[BranchFacts], checked_out: Collection[str]
) -> list[BranchFacts]:
    """A branch checked out in a worktree is already a lane or the main row: not listed twice."""
    return [branch for branch in branches if branch.name not in checked_out]


def parse_refs(text: str) -> list[tuple[str, float | None, str]]:
    """Parse `for-each-ref` rows of name, committer unix time and subject."""
    rows: list[tuple[str, float | None, str]] = []
    for line in text.splitlines():
        parts = line.split("\x1f")
        if len(parts) != 3 or not parts[0]:
            continue
        name, stamp, subject = parts
        rows.append((name, float(stamp) if stamp.isdigit() else None, subject))
    return rows


def parse_worktrees(text: str) -> tuple[WorktreeRecord, ...]:
    records: list[WorktreeRecord] = []
    block: dict[str, str] = {}
    for line in [*text.splitlines(), ""]:
        if line:
            key, _, value = line.partition(" ")
            block[key] = value
            continue
        if "worktree" in block and "bare" not in block:
            branch = block.get("branch", "")
            branch = branch.removeprefix("refs/heads/") if branch else "(detached)"
            records.append(
                WorktreeRecord(
                    path=block["worktree"],
                    head=block.get("HEAD") or None,
                    branch=branch,
                    prunable="prunable" in block,
                )
            )
        block = {}
    return tuple(records)


def parse_counts(text: str | None) -> tuple[int, int] | None:
    """Parse `git rev-list --left-right --count A...B` output as (left, right)."""
    if not text:
        return None
    parts = text.split()
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        return None
    return int(parts[0]), int(parts[1])


def parse_status_paths(lines: Sequence[str]) -> list[str]:
    names: list[str] = []
    for line in lines[:DIRTY_SCAN_LIMIT]:
        name = line[3:].split(" -> ")[-1].strip().strip('"')
        if name:
            names.append(name)
    return names


def repository_trunk(main: Path) -> str:
    """The trunk the repository's configuration names, read by the one configuration reader in the nwwork mode; the default when no tier names a usable one."""
    from nwcore.configuration import ConfigurationLocations, read_tier
    from nwcore.configuration.tiers import REPOSITORY
    from nwcore.domain.configuration.common_keys import LANES_TRUNK
    from nwwork.configuration.mode import NWWORK_MODE

    reading = read_tier(NWWORK_MODE, REPOSITORY, ConfigurationLocations.of(main))
    value = reading.values.get(LANES_TRUNK)
    if (
        reading.unknown
        or reading.defects
        or not isinstance(value, str)
        or not value.strip()
    ):
        return DEFAULT_TRUNK
    return value.strip()


def parse_mem_available(text: str | None) -> int | None:
    if not text:
        return None
    match = re.search(r"^MemAvailable:\s+(\d+)\s+kB", text, re.MULTILINE)
    return int(match.group(1)) * 1024 if match else None


# ── Pure core: todo reducer ─────────────────────────────────────────────────


def empty_todo() -> TodoState:
    return TodoState(seq=0, updated=None, items=())


def _item_id(number: int) -> str:
    return f"t-{number:04d}"


def _check_status(status: str) -> None:
    if status in OLD_STATUS_MOVES:
        raise TodoError(
            refusal_text(
                f"the status {status!r} is of the first vocabulary and is no longer used",
                "the board keeps the six current statuses, and the loader refuses the old names until they are moved",
                f"run nwboard todo migrate once to move every stored item to its new status, or write one of {', '.join(TODO_STATUSES)} where you give the status yourself",
            )
        )
    if status not in TODO_STATUSES:
        raise TodoError(
            refusal_text(
                f"the status {status!r} is not one of the statuses of the board",
                "a card is in one of the statuses the columns show, and no other status is kept",
                f"use one of {', '.join(TODO_STATUSES)}",
            )
        )


def _check_text(phase: str, text: str) -> None:
    if not phase.strip() or not text.strip():
        raise TodoError(
            refusal_text(
                "the card has an empty phase or an empty text",
                "a card needs a phase and a text to be listed and found again",
                "give the phase with --phase P1 and the text as a non-empty argument, then run the command again",
            )
        )


def _check_tag(tag: str) -> None:
    if tag not in TAG_VALUES:
        raise TodoError(
            refusal_text(
                f"the tag {tag!r} is not one of the tags of the board",
                "a tag marks a card as tonight, later or none, and no other tag is kept",
                f"use one of {', '.join(TAG_VALUES)}",
            )
        )


def _find(state: TodoState, item_id: str) -> TodoItem:
    for item in state.items:
        if item.id == item_id:
            return item
    raise TodoError(
        refusal_text(
            f"there is no card {item_id} in the board",
            "a verb names the card it changes, and that card is not in the store",
            "run nwboard todo list to see the ids of the cards, then run the verb with one of them",
        )
    )


def _stamped(
    started: str | None, finished: str | None, status: str, now: str
) -> tuple[str | None, str | None]:
    """Start and finish stamps after a move to ``status`` at ``now``.

    The first move to doing stamps the start and later moves never overwrite it;
    done stamps the finish; any other status clears the finish. Nothing is inferred: an
    item that was never started keeps no start.
    """
    if status == Status.DOING and not started:
        started = now
    if status == Status.DONE:
        return started, finished or now
    return started, None


def _refuse_release_number(field: str, value: str) -> None:
    """Raise the refusal of a release number stored as a phase or an epic, with what, why and how."""
    refusal = refusal_for(field, value)
    if refusal is not None:
        what, why, how = refusal
        raise TodoError(
            f"the card is not changed\n  WHAT: {what}\n  WHY: {why}\n  HOW: {how}"
        )


def add_item(  # noqa: PLR0913 - the todo record has phase, title, text, status, tag, time
    state: TodoState,
    *,
    phase: str,
    text: str,
    status: str = Status.BACKLOG,
    tag: str = "none",
    title: str = "",
    size: str = "",
    now: str,
) -> tuple[TodoState, TodoItem]:
    _check_text(phase, text)
    _refuse_release_number("phase", phase.strip())
    _check_status(status)
    _check_tag(tag)
    _check_size(size)
    number = state.seq + 1
    started, finished = _stamped(None, None, status, now)
    item = TodoItem(
        id=_item_id(number),
        phase=phase.strip(),
        text=text.strip(),
        title=title.strip(),
        size=size,
        status=status,
        note=None,
        updated=now,
        tag=tag,
        added=now,
        started_at=started,
        finished_at=finished,
    )
    return replace(state, seq=number, updated=now, items=(*state.items, item)), item


def _noted(old: str | None, new: str | None) -> str | None:
    if new is None:
        return old
    if not new:
        return None
    return f"{old} || {new}" if old else new


def set_status(
    state: TodoState,
    item_id: str,
    status: str,
    *,
    note: str | None = None,
    now: str,
) -> tuple[TodoState, TodoItem]:
    _check_status(status)
    old = _find(state, item_id)
    kept = _noted(old.note, note)
    kept_who = old.who if status == Status.DOING else None
    started, finished = _stamped(old.started_at, old.finished_at, status, now)
    item = replace(
        old,
        status=status,
        note=kept,
        updated=now,
        who=kept_who,
        started_at=started,
        finished_at=finished,
        ordinal=None,
    )
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, updated=now, items=items), item


def set_who(
    state: TodoState, item_id: str, who: str, *, now: str
) -> tuple[TodoState, TodoItem]:
    """Record who works on an in-progress item; refused for any other status."""
    old = _find(state, item_id)
    if old.status != Status.DOING:
        raise TodoError(
            refusal_text(
                f"the card {item_id} is {old.status}, not doing",
                "a person is recorded on a card only while the card is in doing",
                "start the card with nwboard todo start <id> --who <name>, or leave the who step out",
            )
        )
    if not who.strip():
        raise TodoError(
            refusal_text(
                "the name of who works on the card is empty",
                "the name records who is doing the card, and an empty name records nobody",
                "give the name with --who <name>, using a non-empty name",
            )
        )
    item = replace(old, who=who.strip(), updated=now)
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, updated=now, items=items), item


def set_tag(
    state: TodoState, item_id: str, tag: str, *, now: str
) -> tuple[TodoState, TodoItem]:
    _check_tag(tag)
    old = _find(state, item_id)
    item = replace(old, tag=tag, updated=now)
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, updated=now, items=items), item


def set_title(
    state: TodoState, item_id: str, title: str, *, now: str
) -> tuple[TodoState, TodoItem]:
    """Set the short title of an item; an empty title returns it to the first clause of
    its text."""
    item = replace(_find(state, item_id), title=title.strip(), updated=now)
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, updated=now, items=items), item


def _check_size(size: str) -> None:
    if size != "" and size not in SIZE_LABELS:
        raise TodoError(
            refusal_text(
                f"the size {size!r} is not one of the sizes of the board",
                "the size decides the WIP limit a card counts against, so only the sizes the board knows are kept",
                f"use one of {', '.join(SIZE_LABELS)}, or give no size",
            )
        )


def set_size(
    state: TodoState, item_id: str, size: str, *, now: str
) -> tuple[TodoState, TodoItem]:
    """Set the estimate of an item: S, M or L; an empty size clears it."""
    _check_size(size)
    item = replace(_find(state, item_id), size=size, updated=now)
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, updated=now, items=items), item


def set_epic(
    state: TodoState, item_id: str, epic: str, *, now: str
) -> tuple[TodoState, TodoItem]:
    """Set the epic of an item; a blank value clears it, so no item stores an empty epic."""
    item = replace(_find(state, item_id), epic=epic.strip() or None, updated=now)
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, updated=now, items=items), item


def set_delivery(state: TodoState, item_id: str, delivery: str) -> TodoState:
    """The delivery folder that claims the card; the claim outlives the folder so a deleted one is reported."""
    old = _find(state, item_id)
    item = replace(old, delivery=delivery)
    items = tuple(
        item if existing.id == item_id else existing for existing in state.items
    )
    return replace(state, items=items)


def retag_from_notes(state: TodoState, *, now: str) -> tuple[TodoState, int]:
    """One-time migration: notes starting STASERA or DOPO become a tag.

    The keyword leaves the note; a note that becomes empty is dropped.
    """
    items: list[TodoItem] = []
    changed = 0
    for item in state.items:
        match = _TAG_PREFIX.match(item.note or "")
        if match is None:
            items.append(item)
            continue
        changed += 1
        rest = match.group("rest").strip() or None
        items.append(
            replace(item, tag=_NOTE_TAGS[match.group("kw")], note=rest, updated=now)
        )
    if changed == 0:
        return state, 0
    return replace(state, updated=now, items=tuple(items)), changed


def remove_item(
    state: TodoState, item_id: str, *, now: str
) -> tuple[TodoState, TodoItem]:
    old = _find(state, item_id)
    items = tuple(existing for existing in state.items if existing.id != item_id)
    return replace(state, updated=now, items=items), old


def _import_stamp(raw: Mapping[str, object], key: str) -> str | None:
    value = raw.get(key)
    if value is not None and not isinstance(value, str):
        raise TodoError(
            refusal_text(
                f"the import field {key} is not text or null",
                "a card's stamp is a text time, or nothing, and the board cannot keep another type",
                f"set {key} in the import entry to a text value, or to null, then run the command again",
            )
        )
    return value or None


class _Entry(NamedTuple):
    phase: str
    text: str
    status: str
    note: str | None
    tag: str | None
    started_at: str | None
    finished_at: str | None


def _import_entry(raw: object) -> _Entry:
    if not isinstance(raw, Mapping):
        raise TodoError(
            refusal_text(
                "an import entry is not an object",
                "each entry of the import is one card, written as an object with phase and text",
                'write each entry as an object such as {"phase": "P1", "text": "..."}',
            )
        )
    phase, text = raw.get("phase"), raw.get("text")
    if not isinstance(phase, str) or not isinstance(text, str):
        raise TodoError(
            refusal_text(
                "an import entry has no phase or no text as text",
                "a card needs a phase and a text, and both must be strings",
                "give the entry a string phase and a string text, then run the command again",
            )
        )
    _check_text(phase, text)
    status = raw.get("status", Status.BACKLOG)
    _check_status(str(status))
    note = raw.get("note")
    if note is not None and not isinstance(note, str):
        raise TodoError(
            refusal_text(
                "the import note is not text or null",
                "a note is a line of text on the card, or nothing",
                "set note in the import entry to a text value, or to null",
            )
        )
    tag = raw.get("tag")
    if tag is not None:
        if not isinstance(tag, str):
            raise TodoError(
                refusal_text(
                    "the import tag is not text",
                    "a tag is one of the words tonight, later or none, written as text",
                    "set tag in the import entry to tonight, later or none",
                )
            )
        _check_tag(tag)
    return _Entry(
        phase.strip(),
        text.strip(),
        Status(str(status)),
        note or None,
        tag,
        _import_stamp(raw, "started_at"),
        _import_stamp(raw, "finished_at"),
    )


def replace_items(
    state: TodoState, entries: Sequence[object], *, now: str
) -> TodoState:
    """Replace every item. Entries matching an old (phase, text) keep its id and,
    unless the entry names a tag, its tag."""
    rows = [_import_entry(entry) for entry in entries]
    prior: dict[tuple[str, str], TodoItem] = {}
    for item in state.items:
        prior.setdefault((item.phase, item.text), item)
    claimed: set[str] = set()
    seq = state.seq
    items: list[TodoItem] = []
    for entry in rows:
        phase, text, status, note, tag = entry[:5]
        old = prior.get((phase, text))
        if old is not None and old.id not in claimed:
            claimed.add(old.id)
            kept_tag = old.tag if tag is None else tag
            unchanged = (old.status, old.note, old.tag) == (status, note, kept_tag)
            started, finished = (
                (old.started_at, old.finished_at)
                if unchanged
                else _stamped(old.started_at, old.finished_at, status, now)
            )
            started = entry.started_at or started
            finished = (
                (entry.finished_at or finished) if status == Status.DONE else None
            )
            items.append(
                replace(old, started_at=started, finished_at=finished)
                if unchanged
                else replace(
                    old,
                    status=status,
                    note=note,
                    tag=kept_tag,
                    updated=now,
                    started_at=started,
                    finished_at=finished,
                )
            )
            continue
        seq += 1
        started, finished = _stamped(None, None, status, now)
        items.append(
            TodoItem(
                _item_id(seq),
                phase,
                text,
                status,
                note,
                now,
                tag or "none",
                added=now,
                started_at=entry.started_at or started,
                finished_at=(entry.finished_at or finished)
                if status == Status.DONE
                else None,
            )
        )
    return TodoState(seq=seq, updated=now, items=tuple(items))


def parse_import(text: str) -> list[object]:
    try:
        value = json.loads(text)
    except ValueError as err:
        raise TodoError(
            refusal_text(
                f"the import is not valid JSON: {err}",
                "the import reads a JSON list of cards, and the board cannot read a file that is not JSON",
                "write the import as a JSON list of entries with phase and text, then run the command again",
            )
        ) from err
    if not isinstance(value, list):
        raise TodoError(
            refusal_text(
                "the import is not a JSON list",
                "the import replaces every card, so it is read as a list of entries only",
                'write the import as a JSON list of entries, such as [{"phase": "P1", "text": "..."}]',
            )
        )
    return value


def _stored_stamp(raw: Mapping[str, object], key: str) -> str | None:
    """A stamp as stored; absent in files written before the field existed."""
    value = raw.get(key)
    return value if isinstance(value, str) and value else None


def _stored_epic(raw: Mapping[str, object]) -> str | None:
    """The epic as stored; an absent or blank epic is no epic."""
    value = raw.get("epic")
    return (value.strip() or None) if isinstance(value, str) else None


def migrate_stored(obj: object) -> tuple[dict[str, object], int]:
    """The stored file with each item of the first vocabulary moved to its new status.

    Pure: the input is not changed, and a moved item changes only its status and its epic;
    every other field stays as it is. A status that is neither old nor new is refused,
    because the migration must not guess the column of a card. Returns the file and the
    number of items moved."""
    if not isinstance(obj, Mapping) or not isinstance(obj.get("items"), list):
        raise TodoError(
            refusal_text(
                "the todo file is not an object with an items list",
                "the migration reads the cards from the items list of the file",
                "restore todo.json from a backup, or write it as an object with an items list",
            )
        )
    items: list[dict[str, object]] = []
    moved = 0
    for raw in obj["items"]:
        if not isinstance(raw, Mapping):
            raise TodoError(
                refusal_text(
                    "a card in the todo file is not an object",
                    "each card is stored as one object with its fields",
                    "restore the card from a backup, or remove it from the items list",
                )
            )
        status = raw.get("status")
        if isinstance(status, str) and status in OLD_STATUS_MOVES:
            new_status, epic = OLD_STATUS_MOVES[status]
            items.append({**raw, "status": new_status.value, "epic": epic})
            moved += 1
        elif isinstance(status, str) and status in TODO_STATUSES:
            items.append(dict(raw))
        else:
            raise TodoError(
                refusal_text(
                    f"the card {raw.get('id')} has the unknown status {status!r}",
                    "migrate does not guess the column of a card",
                    f"set its status to one of {', '.join(TODO_STATUSES)} or remove the card, then run nwboard todo migrate again",
                )
            )
    return {**obj, "items": items}, moved


def todo_from_json(obj: object) -> TodoState:
    if not isinstance(obj, Mapping) or not isinstance(obj.get("items"), list):
        raise TodoError(
            refusal_text(
                "the todo file is not an object with an items list",
                "the board reads the cards from the items list of the file",
                "restore todo.json from a backup, or write it as an object with an items list",
            )
        )
    items: list[TodoItem] = []
    for raw in obj["items"]:
        if not isinstance(raw, Mapping):
            raise TodoError(
                refusal_text(
                    "a card in the todo file is not an object",
                    "each card is stored as one object with its fields",
                    "restore the card from a backup, or remove it from the items list",
                )
            )
        item_id, phase, text, status = (
            raw.get(k) for k in ("id", "phase", "text", "status")
        )
        if not isinstance(item_id, str) or not TODO_ID.match(item_id):
            raise TodoError(
                refusal_text(
                    f"the card id {item_id!r} is malformed",
                    "a card id is t- followed by four digits, which is how the store names it",
                    "rename the id to t- and four digits in todo.json, or remove the card, then run the command again",
                )
            )
        if (
            not isinstance(phase, str)
            or not isinstance(text, str)
            or not isinstance(status, str)
        ):
            raise TodoError(
                refusal_text(
                    f"the card {item_id} has a field that is not text",
                    "phase, text and status are stored as text, and the board cannot read the card otherwise",
                    "correct the field in todo.json, or remove the card, then run the command again",
                )
            )
        _check_status(status)
        note = raw.get("note")
        tag = raw.get("tag", "none")
        if not isinstance(tag, str) or tag not in TAG_VALUES:
            raise TodoError(
                refusal_text(
                    f"the card {item_id} has the tag {tag!r}, which is not a tag of the board",
                    "a tag is tonight, later or none, and the board keeps no other tag",
                    "set the tag of the card in todo.json to tonight, later or none, then run the command again",
                )
            )
        stamped = str(raw.get("updated") or "")
        stored = raw.get("added")
        items.append(
            TodoItem(
                id=item_id,
                phase=phase,
                text=text,
                status=Status(status),
                note=note if isinstance(note, str) else None,
                updated=stamped,
                added=stored if isinstance(stored, str) and stored else stamped,
                tag=tag,
                who=raw["who"] if isinstance(raw.get("who"), str) else None,
                started_at=_stored_stamp(raw, "started_at"),
                finished_at=_stored_stamp(raw, "finished_at"),
                ordinal=raw["ordinal"] if isinstance(raw.get("ordinal"), int) else None,
                title=raw["title"] if isinstance(raw.get("title"), str) else "",
                size=raw["size"] if raw.get("size") in SIZE_LABELS else "",
                epic=_stored_epic(raw),
                delivery=raw["delivery"]
                if isinstance(raw.get("delivery"), str)
                else None,
                commit=raw["commit"] if isinstance(raw.get("commit"), str) else None,
            )
        )
    stored_seq = obj.get("seq", 0)
    if not isinstance(stored_seq, int) or stored_seq < 0:
        raise TodoError(
            refusal_text(
                "the seq of the todo file is not a whole number of at least 0",
                "seq counts the cards ever added, so the next id is written from it",
                "set seq in todo.json to the number of the last card added, or 0, then run the command again",
            )
        )
    highest = max((int(item.id[2:]) for item in items), default=0)
    updated = obj.get("updated")
    return TodoState(
        seq=max(stored_seq, highest),
        updated=updated if isinstance(updated, str) else None,
        items=tuple(items),
    )


def todo_to_json(state: TodoState) -> dict[str, object]:
    return {
        "updated": state.updated,
        "seq": state.seq,
        "items": [
            {
                "id": item.id,
                "phase": item.phase,
                "text": item.text,
                "status": item.status,
                "note": item.note,
                "tag": item.tag,
                "who": item.who,
                "updated": item.updated,
                "added": item.added,
                "started_at": item.started_at,
                "finished_at": item.finished_at,
                "ordinal": item.ordinal,
                "title": item.title,
                "size": item.size,
                "epic": item.epic,
                **({"delivery": item.delivery} if item.delivery is not None else {}),
                **({"commit": item.commit} if item.commit is not None else {}),
            }
            for item in state.items
        ],
    }


def _status_cell(item: TodoItem) -> str:
    cell = f"{item.status:<11}"
    if item.who and item.status == Status.DOING:
        return f"{cell} by {item.who}"
    return cell


def day_of(stamp: str) -> str:
    """YYYY-MM-DD of an ISO stamp; dashes when the stamp has no date."""
    match = re.match(r"\d{4}-\d{2}-\d{2}", stamp)
    return match.group(0) if match else "----------"


NO_DATA: Final = "n.d."


def short_stamp(stamp: str | None) -> str:
    """MM-DD HH:MM of an ISO stamp; n.d. when there is none."""
    match = re.match(r"\d{4}-(\d{2}-\d{2})[T ](\d{2}:\d{2})", stamp or "")
    return f"{match.group(1)} {match.group(2)}" if match else NO_DATA


def duration_text(started: str | None, finished: str | None) -> str:
    """Elapsed time between two stamps (30m, 1h05, 2d3h); empty unless both parse."""
    try:
        seconds = (
            datetime.fromisoformat(finished or "")
            - datetime.fromisoformat(started or "")
        ).total_seconds()
    except ValueError:
        return ""
    minutes = max(0, int(seconds // 60))
    if minutes < 60:
        return f"{minutes}m"
    if minutes < 24 * 60:
        return f"{minutes // 60}h{minutes % 60:02d}"
    return f"{minutes // 1440}d{minutes % 1440 // 60}h"


def stamp_parts(status: str, started: str | None, finished: str | None) -> list[str]:
    """`start MM-DD HH:MM`, `end MM-DD HH:MM`, `1h05`: only what the status calls for.

    The start shows for doing and done (n.d. when it was never recorded) and for any
    item that has one; the end shows for done or when stored; a duration needs both.
    """
    parts: list[str] = []
    if started or status in (Status.DOING, Status.DONE):
        parts.append(f"start {short_stamp(started)}")
    if finished or status == Status.DONE:
        parts.append(f"end {short_stamp(finished)}")
    if started and finished:
        elapsed = duration_text(started, finished)
        if elapsed:
            parts.append(elapsed)
    return parts


def stamps_text(status: str, started: str | None, finished: str | None) -> str:
    """`start MM-DD HH:MM  end MM-DD HH:MM  1h05`, the joined stamp parts."""
    return "  ".join(stamp_parts(status, started, finished))


def _item_head(item: TodoItem) -> str:
    head = (
        f"{TAG_MARKS[item.tag]} {item.id}  {day_of(item.added)}  "
        f"{_status_cell(item)}  {item.phase}: {item_title(item)}"
    )
    stamps = stamps_text(item.status, item.started_at, item.finished_at)
    return f"{head}  ({stamps})" if stamps else head


TITLE_LIMIT: Final = 70


def short_title(text: str) -> str:
    """The first clause of a text, cut at a word, as a title for an item without one."""
    first = re.split(r"(?<=[.;:])\s", text.strip(), maxsplit=1)[0].rstrip(".;:")
    if len(first) <= TITLE_LIMIT:
        return first
    return first[:TITLE_LIMIT].rsplit(" ", 1)[0].rstrip(",.;:") + "..."


def item_title(item: TodoItem) -> str:
    return item.title or short_title(item.text)


RANKED_STATUSES: Final = (
    Status.DOING,
    Status.BLOCKED,
    Status.INTEGRATED,
    Status.READY,
)


def todo_rank(item: TodoItem) -> int:
    """Todo order: doing, blocked, integrated, ready, then tonight, backlog, later, done."""
    if item.status in RANKED_STATUSES:
        return RANKED_STATUSES.index(item.status)
    place = len(RANKED_STATUSES)
    if item.status == Status.DONE:
        return place + 3
    if item.tag == "tonight":
        return place
    return place + 2 if item.tag == "later" else place + 1


def format_item(item: TodoItem) -> str:
    line = _item_head(item)
    return f"{line}  [{item.note}]" if item.note else line


# ── Shell: git, files, system ───────────────────────────────────────────────


def _git(args: Sequence[str], cwd: Path) -> str | None:
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            errors="replace",
            check=True,
            stdin=subprocess.DEVNULL,
            timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout


def _read_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None


def repo_at(start: Path) -> Repo | None:
    """The repository of the checkout at start, or None when git cannot read a checkout there."""
    common_text = _git(
        ["rev-parse", "--path-format=absolute", "--git-common-dir"], start
    )
    if common_text is None:
        return None
    common = Path(common_text.strip())
    return Repo(main=common.parent, common=common)


def locate_repo(start: Path) -> Repo:
    """The git project that holds start, the folder the command runs in or --repo-root names; refused with what, why and how when git or the project is missing."""
    if shutil.which("git") is None:
        raise TodoError(
            refusal_text(
                "the git program cannot be found on PATH",
                "the board finds the project from its git repository, so it cannot run without git",
                "install git and put its folder on PATH, then run the command again",
            )
        )
    repo = repo_at(start)
    if repo is None:
        raise TodoError(
            refusal_text(
                f"{start} is not inside a git project",
                "the board keeps the cards of a git project, and this folder has no git repository",
                "run git init in the project folder, or pass --repo-root with the folder of a git project",
            )
        )
    return repo


def refusal_text(what: str, why: str, how: str) -> str:
    return f"WHAT: {what}\n  WHY: {why}\n  HOW: {how}"


def board_home(repo: Repo) -> Path:
    override = os.environ.get("NWBOARD_HOME")
    return (
        Path(override) if override else repo.main.joinpath(*LOCATIONS.segments("board"))
    )


def load_todo(path: Path) -> TodoState | None:
    text = _read_text(path)
    if text is None:
        return None
    try:
        obj = json.loads(text)
    except ValueError as err:
        raise TodoError(
            refusal_text(
                f"the store {path} is not valid JSON: {err}",
                "the cards cannot be read, and the board does not overwrite a store it cannot read",
                f"restore {path} from a backup or move it aside, then run the command again",
            )
        ) from err
    return todo_from_json(obj)


def write_atomic(path: Path, text: str) -> None:
    """Write via a temp file in the same directory, then rename over the target."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        Path(tmp).replace(path)
    except BaseException:
        with contextlib.suppress(OSError):
            Path(tmp).unlink()
        raise


def save_todo(path: Path, state: TodoState) -> None:
    write_atomic(
        path, json.dumps(todo_to_json(state), indent=2, ensure_ascii=False) + "\n"
    )


STORE_LOCK_FILE: Final = "todo.lock"
LOCK_WAIT_S: Final = 1.5
LOCK_POLL_S: Final = 0.05


def _lock_refusal(home: Path, what: str, how: str) -> TodoError:
    return TodoError(
        f"the board store {home / 'todo.json'} is not changed\n"
        f"  WHAT: {what}\n"
        "  WHY: a write made without the store lock could overwrite a change another board process has just made, "
        "so the board refuses rather than lose it\n"
        f"  HOW: {how}"
    )


@contextlib.contextmanager
def store_lock(home: Path) -> Iterator[None]:
    """Hold the store for one command: every read that may derive and every write of todo.json runs inside it.

    One exclusive fcntl.flock on <home>/todo.lock, waited for at most LOCK_WAIT_S, then refused. The kernel releases
    the lock when its holder exits, so a killed board never leaves it held. Without fcntl the lock cannot be taken."""
    if fcntl is None:
        raise _lock_refusal(
            home,
            "this platform has no fcntl module, so the store lock cannot be taken",
            "run this command where fcntl exists (Linux or macOS); `todo plan` takes no lock and runs anywhere",
        )
    home.mkdir(parents=True, exist_ok=True)
    lock_path = home / STORE_LOCK_FILE
    try:
        handle = lock_path.open("a+")
    except OSError as error:
        raise _lock_refusal(
            home,
            f"the lock file {lock_path} cannot be opened: {error}",
            f"make {home} writable for this user, then run the command again",
        ) from error
    try:
        deadline = time.monotonic() + LOCK_WAIT_S
        while True:
            try:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as error:
                if time.monotonic() >= deadline:
                    raise _lock_refusal(
                        home,
                        f"another board process holds {lock_path} and did not release it within {LOCK_WAIT_S} s",
                        "wait for that board command to finish (todo, or a derivation), then run this one again",
                    ) from error
                time.sleep(LOCK_POLL_S)
        yield
    finally:
        handle.close()


def _disk_free() -> int | None:
    try:
        stat = os.statvfs("/")
    except OSError:
        return None
    return stat.f_bavail * stat.f_frsize


def _ctime(path: Path) -> float | None:
    try:
        return path.stat().st_ctime
    except OSError:
        return None


def _mtime(path: Path) -> float | None:
    try:
        return path.lstat().st_mtime
    except OSError:
        return None


def _admin_dirs(common: Path) -> dict[str, Path]:
    """Map each worktree path to its .git/worktrees/<name> admin directory."""
    root = common / "worktrees"
    mapping: dict[str, Path] = {}
    if not root.is_dir():
        return mapping
    for admin in root.iterdir():
        text = _read_text(admin / "gitdir")
        if text:
            mapping[os.path.normpath(Path(text.strip()).parent)] = admin
    return mapping


def _last_commit(main: Path, head: str | None) -> tuple[float | None, str]:
    if head is None:
        return None, ""
    out = _git(["log", "-1", "--format=%ct%x1f%s", head], main)
    if not out or "\x1f" not in out:
        return None, ""
    stamp, _, subject = out.strip().partition("\x1f")
    return (float(stamp) if stamp.isdigit() else None), subject


def _ahead_behind(
    main: Path, trunk: str, head: str | None
) -> tuple[int | None, int | None]:
    if head is None:
        return None, None
    counts = parse_counts(
        _git(["rev-list", "--left-right", "--count", f"{trunk}...{head}"], main)
    )
    if counts is None:
        return None, None
    behind, ahead = counts
    return behind, ahead


def _lane_facts(
    record: WorktreeRecord, repo: Repo, trunk: str, admin: Path | None
) -> LaneFacts:
    path = Path(os.path.normpath(record.path))
    opened = _ctime(admin / "gitdir") if admin is not None else None
    commit_ts, subject = _last_commit(repo.main, record.head)
    behind, ahead = _ahead_behind(repo.main, trunk, record.head)
    status = (
        []
        if record.prunable or not path.is_dir()
        else (_git(["status", "--porcelain"], path) or "").splitlines()
    )
    mtimes = [
        m
        for m in (_mtime(path / name) for name in parse_status_paths(status))
        if m is not None
    ]
    return LaneFacts(
        path=str(path),
        branch=record.branch,
        under_lanes=path.is_relative_to(repo.main / "lanes"),
        prunable=record.prunable,
        ahead=ahead,
        behind=behind,
        dirty=len(status),
        opened_ts=opened,
        activity_ts=lane_activity(commit_ts, mtimes, opened),
        subject=lane_subject(subject, commit_ts, opened),
        commit_ts=commit_ts,
    )


def _lane_list(repo: Repo, trunk: str) -> list[LaneFacts]:
    porcelain = _git(["worktree", "list", "--porcelain"], repo.main)
    if porcelain is None:
        return []
    admin_for = _admin_dirs(repo.common)
    main_path = os.path.normpath(str(repo.main))
    return [
        _lane_facts(record, repo, trunk, admin_for.get(os.path.normpath(record.path)))
        for record in parse_worktrees(porcelain)
        if os.path.normpath(record.path) != main_path
    ]


def _main_row(repo: Repo, trunk: str) -> MainRow | None:
    branch = _git(["rev-parse", "--abbrev-ref", "HEAD"], repo.main)
    sha = _git(["rev-parse", "--short", "HEAD"], repo.main)
    if branch is None or sha is None:
        return None
    status = _git(["status", "--porcelain"], repo.main) or ""
    counts = parse_counts(
        _git(
            ["rev-list", "--left-right", "--count", f"origin/{trunk}...HEAD"], repo.main
        )
    )
    behind, ahead = counts if counts else (None, None)
    return MainRow(
        branch=branch.strip(),
        sha=sha.strip(),
        dirty=len(status.splitlines()),
        trunk=trunk,
        ahead=ahead,
        behind=behind,
    )


def _branch_facts(repo: Repo, trunk: str) -> list[BranchFacts]:
    refs = _git(
        [
            "for-each-ref",
            "--format=%(refname:lstrip=2)\x1f%(committerdate:unix)\x1f%(contents:subject)",
            "refs/heads",
        ],
        repo.main,
    )
    facts: list[BranchFacts] = []
    for name, stamp, subject in parse_refs(refs or ""):
        if name == trunk:
            continue
        counts = parse_counts(
            _git(
                ["rev-list", "--left-right", "--count", f"{trunk}...{name}"], repo.main
            )
        )
        if counts is None:
            continue
        behind, ahead = counts
        facts.append(
            BranchFacts(
                name=name, ahead=ahead, behind=behind, last_ts=stamp, subject=subject
            )
        )
    return facts


# ── Backlog.md board: the todo as task files the board reads and writes ─────────

BACKLOG_COLUMNS: Final = tuple(BOARD_COLUMN_TITLES.values())
BACKLOG_STATUS_OF_COLUMN: Final = {
    title: status for status, title in BOARD_COLUMN_TITLES.items()
}
ORDINAL_BAND: Final = 1_000_000
DONE_ON_BOARD: Final = 15
KANBAN_DIR: Final = LOCATIONS.segment("board.kanban")
BACKLOG_DIR: Final = LOCATIONS.segment("board.kanban.backlog")
TASKS_DIR: Final = LOCATIONS.segment("board.kanban.backlog.tasks")
COMPLETED_DIR: Final = LOCATIONS.segment("board.kanban.backlog.completed")
ARCHIVE_DIR: Final = LOCATIONS.segment("board.kanban.backlog.archive")
ARCHIVE_TASKS_DIR: Final = LOCATIONS.segment("board.kanban.backlog.archive.tasks")
MANIFEST_NAME: Final = ".nwboard-ids"
MANIFEST_VERSION: Final = "#v2-title-description"
SLUG_LIMIT: Final = 50
_NOT_SLUG: Final = re.compile(r"[^A-Za-z0-9]+")
_FRONT_LINE: Final = re.compile(r"^([A-Za-z_]+):\s*(.*)$")
_DESCRIPTION: Final = re.compile(
    r"<!-- SECTION:DESCRIPTION:BEGIN -->\n?(.*?)\n?<!-- SECTION:DESCRIPTION:END -->",
    re.DOTALL,
)


@dataclass(frozen=True)
class BacklogCard:
    """What one Backlog.md task file says about a todo item (the board is edited there)."""

    number: int
    title: str
    column: str
    phase: str
    ordinal: int | None
    red: bool
    text: str | None  # None with note: no description section, an older file
    note: str | None
    size: str = ""
    path: Path | None = None


def backlog_config_text() -> str:
    columns = ", ".join(json.dumps(name) for name in BACKLOG_COLUMNS)
    return (
        'project_name: "nwave-board"\n'
        f"default_status: {json.dumps(BOARD_COLUMN_TITLES[Status.BACKLOG])}\n"
        f"statuses: [{columns}]\n"
        "remote_operations: false\n"
        "auto_commit: false\n"
        "check_active_branches: false\n"
    )


def backlog_task_number(item_id: str) -> int:
    return int(item_id.removeprefix("t-"))


def backlog_task_file_name(item: TodoItem) -> str:
    slug = _NOT_SLUG.sub("-", item_title(item)).strip("-")[:SLUG_LIMIT].strip("-")
    return f"task-{backlog_task_number(item.id)} - {slug}.md"


SIZE_STEP: Final = 10_000
SIZE_RANK: Final = {"S": 0, "M": 1, "L": 2, "": 3}


def derived_ordinal(item: TodoItem) -> int:
    """Where the list puts the item inside its column: tonight first, later last, and
    the newest first among the done. Open items go Small, Medium, Large, unsized, and by
    number inside a size. It depends on the item alone, so no move of another item
    changes it."""
    number = backlog_task_number(item.id)
    if item.status == Status.DONE:
        place = ORDINAL_BAND - number
    else:
        place = SIZE_RANK[item.size] * SIZE_STEP + number
    return todo_rank(item) * ORDINAL_BAND + place


def card_for_item(item: TodoItem) -> BacklogCard:
    ordinal = item.ordinal if item.ordinal is not None else derived_ordinal(item)
    return BacklogCard(
        number=backlog_task_number(item.id),
        title=item_title(item),
        column=BOARD_COLUMN_TITLES[item.status],
        phase=item.phase,
        ordinal=ordinal,
        red=item.epic == DEFECT_EPIC,
        size=item.size,
        text=item.text.strip(),
        note=(item.note or "").strip(),
    )


def _yaml_list(key: str, values: Sequence[str]) -> list[str]:
    if not values:
        return [f"{key}: []"]
    return [f"{key}:", *(f"  - {json.dumps(value)}" for value in values)]


def backlog_task_text(item: TodoItem, live: str = "") -> str:
    """One todo item as a Backlog.md task file; the board edits it, sync_from_backlog
    reads the edits back."""
    card = card_for_item(item)
    head = [
        "---",
        f"id: TASK-{card.number}",
        f"title: {json.dumps(card.title, ensure_ascii=False)}",
        f"status: {json.dumps(card.column)}",
        *_yaml_list("assignee", [item.who] if item.who else []),
        f"created_date: {json.dumps(item.added or item.updated)}",
        *_yaml_list(
            "labels",
            [
                *([card.phase] if card.phase else []),
                *([SIZE_LABELS[card.size]] if card.size else []),
            ],
        ),
        "dependencies: []",
    ]
    if card.red:
        head.append("priority: high")
    head.append(f"ordinal: {card.ordinal}")
    description = [
        "## Description",
        "",
        "<!-- SECTION:DESCRIPTION:BEGIN -->",
        _description_text(card.text or "", card.note or ""),
        "<!-- SECTION:DESCRIPTION:END -->",
    ]
    notes = (
        ["", "## Implementation Notes", "", LIVE_BEGIN, live, LIVE_END] if live else []
    )
    return "\n".join([*head, "---", "", *description, *notes, ""])


NOTE_SEPARATOR: Final = "\n\nNota: "
LIVE_BEGIN: Final = "<!-- SECTION:NOTES:BEGIN -->"
LIVE_END: Final = "<!-- SECTION:NOTES:END -->"
LANE_PREFIX: Final = LANE_BRANCH_PREFIX
LANE_GONE: Final = (
    "The lane of this card no longer exists: it was integrated or removed. "
    "The card is not in a lane any more: move it with todo start, integrate, done, block, "
    "ready or backlog."
)


def _description_text(text: str, note: str) -> str:
    """What the card description says: the text, then the note after a separator."""
    return f"{text}{NOTE_SEPARATOR}{note}" if note else text


def _split_description(description: str) -> tuple[str, str]:
    text, _, note = description.partition(NOTE_SEPARATOR)
    return text.strip(), note.strip()


def _yaml_scalar(raw: str) -> str:
    raw = raw.strip()
    if raw.startswith('"'):
        try:
            return str(json.loads(raw))
        except ValueError:
            return raw
    if len(raw) >= 2 and raw.startswith("'") and raw.endswith("'"):
        return raw[1:-1].replace("''", "'")
    return raw


def _front_matter(text: str) -> tuple[dict[str, str | list[str]], str] | None:
    """The flat front matter of a task file and its body; None when there is none."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    end = next((n for n in range(1, len(lines)) if lines[n].strip() == "---"), None)
    if end is None:
        return None
    fields: dict[str, str | list[str]] = {}
    key = ""
    for line in lines[1:end]:
        entry = line.strip()
        current = fields.get(key)
        if entry.startswith("- ") and isinstance(current, list):
            current.append(_yaml_scalar(entry[2:]))
        elif line[:1] in (" ", "\t") and isinstance(current, str):
            fields[key] = f"{current} {entry}".strip()
        elif match := _FRONT_LINE.match(line):
            key, value = match.groups()
            if value.startswith("["):
                inner = value.strip()[1:-1]
                fields[key] = [_yaml_scalar(p) for p in inner.split(",") if p.strip()]
            else:
                folded = re.fullmatch(r"[>|][+-]?", value.strip())
                if value.strip() == "":
                    fields[key] = []
                else:
                    fields[key] = "" if folded else _yaml_scalar(value)
    return fields, "\n".join(lines[end + 1 :])


def _size_of_labels(labels: object) -> str:
    """The size a card's labels carry after the phase label, or none."""
    if not isinstance(labels, list):
        return ""
    named = {name: key for key, name in SIZE_LABELS.items()}
    return next((named[label] for label in labels[1:] if label in named), "")


def parse_backlog_card(text: str, path: Path | None = None) -> BacklogCard | None:
    parsed = _front_matter(text)
    if parsed is None:
        return None
    fields, body = parsed
    number = re.search(r"\d+", str(fields.get("id", "")))
    if number is None:
        return None
    labels = fields.get("labels")
    ordinal = str(fields.get("ordinal", "")).strip()
    described = _DESCRIPTION.search(body)
    text, note = _split_description(described.group(1)) if described else (None, None)
    return BacklogCard(
        number=int(number.group()),
        title=str(fields.get("title", "")).strip(),
        column=str(fields.get("status", "")).strip(),
        phase=labels[0] if isinstance(labels, list) and labels else "",
        ordinal=int(float(ordinal))
        if re.fullmatch(r"-?\d+(\.\d+)?", ordinal)
        else None,
        text=text,
        note=note,
        red=str(fields.get("priority", "")).strip() == "high",
        size=_size_of_labels(labels),
        path=path,
    )


PARKED_SHELVES: Final = (f"{ARCHIVE_DIR}/{ARCHIVE_TASKS_DIR}",)


def _is_parked(card: BacklogCard) -> bool:
    return card.path is not None and any(
        card.path.parent.as_posix().endswith(f"{BACKLOG_DIR}/{shelf}")
        for shelf in PARKED_SHELVES
    )


def read_backlog_cards(directory: Path) -> dict[int, BacklogCard]:
    """Every task file of the board, its completed shelf and the shelves the board parks
    a card on (drafts, archive), by task number."""
    cards: dict[int, BacklogCard] = {}
    for shelf in (TASKS_DIR, COMPLETED_DIR, *PARKED_SHELVES):
        for path in sorted((directory / BACKLOG_DIR / shelf).glob("*.md")):
            card = parse_backlog_card(path.read_text(encoding="utf-8"), path)
            if card is not None:
                cards[card.number] = card
    return cards


def draft_titles(directory: Path) -> set[str]:
    """The titles of the cards demoted to drafts. A draft gets a number of its own, so a
    demoted card is recognised by its title, never by its number."""
    titles: set[str] = set()
    for path in sorted((directory / BACKLOG_DIR / "drafts").glob("*.md")):
        card = parse_backlog_card(path.read_text(encoding="utf-8"), path)
        if card is not None:
            titles.add(card.title)
    return titles


def _card_key(card: BacklogCard) -> tuple[object, ...]:
    return (
        card.title,
        card.column,
        card.phase,
        card.size,
        card.ordinal,
        card.text,
        card.note,
        card.red,
    )


def _pinned_ordinal(item: TodoItem, ordinal: int | None) -> int | None:
    """The ordinal the item keeps: none while it equals where the list puts the item."""
    if ordinal is None or ordinal == derived_ordinal(replace(item, ordinal=None)):
        return None
    return ordinal


def _with_card_edits(item: TodoItem, card: BacklogCard, now: str) -> TodoItem:
    expected = card_for_item(item)
    text = expected.text if card.text is None else card.text
    note = expected.note if card.note is None else card.note
    seen = replace(card, text=text, note=note, red=expected.red)
    if _card_key(seen) == _card_key(expected):
        return item
    status = BACKLOG_STATUS_OF_COLUMN.get(card.column, item.status)
    moved = item
    if status != item.status:
        started, finished = _stamped(item.started_at, item.finished_at, status, now)
        moved = replace(
            item,
            status=status,
            who=item.who if status == Status.DOING else None,
            started_at=started,
            finished_at=finished,
        )
    edited = replace(
        moved,
        title=card.title or item.title,
        text=text or item.text,
        phase=theme_phase(theme_phase(card.phase) or item.phase) or "",
        size=card.size,
        note=(note or "").strip() or None,
        updated=now,
    )
    return replace(edited, ordinal=_pinned_ordinal(edited, card.ordinal))


def _item_from_card(card: BacklogCard, now: str) -> TodoItem:
    status = BACKLOG_STATUS_OF_COLUMN.get(card.column, Status.BACKLOG)
    started, finished = _stamped(None, None, status, now)
    item = TodoItem(
        id=_item_id(card.number),
        phase=theme_phase(card.phase) or "board",
        size=card.size,
        title=card.title or "(untitled)",
        text=card.text or card.title or "(untitled)",
        status=status,
        note=(card.note or "").strip() or None,
        updated=now,
        added=now,
        started_at=started,
        finished_at=finished,
    )
    return replace(item, ordinal=_pinned_ordinal(item, card.ordinal))


def _read_manifest(directory: Path) -> set[int] | None:
    path = directory / BACKLOG_DIR / MANIFEST_NAME
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").split()
    if not lines or lines[0] != MANIFEST_VERSION:
        return None
    return {int(line) for line in lines[1:]}


def sync_from_backlog(directory: Path, state: TodoState, *, now: str) -> TodoState:
    """The todo with what was done on the board: cards moved, retitled, described,
    reordered, added or deleted. Without a manifest the board was never exported, so
    nothing is read."""
    manifest = _read_manifest(directory)
    if manifest is None:
        return state
    cards = read_backlog_cards(directory)
    drafted = draft_titles(directory)
    items: list[TodoItem] = []
    for item in state.items:
        number = backlog_task_number(item.id)
        card = cards.get(number)
        if card is not None:
            items.append(
                item if _is_parked(card) else _with_card_edits(item, card, now)
            )
        elif number not in manifest or item_title(item) in drafted:
            items.append(item)
    known = {backlog_task_number(item.id) for item in state.items}
    items.extend(
        _item_from_card(card, now)
        for number, card in sorted(cards.items())
        if number not in known
    )
    if tuple(items) == state.items:
        return state
    return replace(state, updated=now, seq=max([state.seq, *cards]), items=tuple(items))


def synced_todo(home: Path, state: TodoState | None, now: str) -> TodoState | None:
    """The todo with the board edits merged in; todo.json is rewritten when they exist."""
    if state is None:
        return None
    merged = sync_from_backlog(home / KANBAN_DIR, state, now=now)
    if merged != state:
        save_todo(home / "todo.json", merged)
    return merged


def lane_live_text(facts: LaneFacts, now: float) -> str:
    ahead = "unknown" if facts.ahead is None else str(facts.ahead)
    return "\n".join(
        [
            f"Lane {facts.branch}, read from git when the board last refreshed",
            f"- {classify_lane(facts, now).reason}",
            f"- commits ahead of the trunk: {ahead}",
            f"- last commit: {facts.subject}",
            f"- uncommitted paths: {facts.dirty}",
        ]
    )


def is_lane_card(item: TodoItem) -> bool:
    """A card a git lane holds while it is doing: it stays outside the epic lanes."""
    return item.status == Status.DOING and (item.who or "").startswith(LANE_PREFIX)


def _lane_items(state: TodoState) -> list[TodoItem]:
    return [item for item in state.items if is_lane_card(item)]


# ── Board view: the six columns, the epic lanes and the cards of the board JSON ──


@dataclass(frozen=True)
class BoardColumn:
    status: Status
    title: str


@dataclass(frozen=True)
class BoardLane:
    epic: str | None
    title: str
    cells: Mapping[Status, tuple[str, ...]]


@dataclass(frozen=True)
class BoardCard:
    id: str
    title: str
    column: Status
    epic: str | None
    lane_card: bool
    size: str
    tag: str


@dataclass(frozen=True)
class BoardView:
    columns: tuple[BoardColumn, ...]
    lanes: tuple[BoardLane, ...]
    lane_cards: Mapping[Status, tuple[str, ...]]
    cards: tuple[BoardCard, ...]


def _cells(items: Iterable[TodoItem]) -> dict[Status, tuple[str, ...]]:
    """The ids of the items in each column, in board order; every column is present."""
    ordered = sorted(items, key=board_order)
    return {
        status: tuple(item.id for item in ordered if item.status == status)
        for status in BOARD_COLUMN_TITLES
    }


def board_view(state: TodoState) -> BoardView:
    """The one owner of the board grouping: the epic lanes across the six columns, the
    git-lane cards kept outside them, and every card with its column and epic."""
    epic_items = [item for item in state.items if not is_lane_card(item)]
    epics = sorted({item.epic for item in epic_items if item.epic}, key=str.casefold)
    lanes = [
        BoardLane(epic, epic, _cells(item for item in epic_items if item.epic == epic))
        for epic in epics
    ]
    loose = [item for item in epic_items if item.epic is None]
    if loose:
        lanes.append(BoardLane(None, NO_EPIC_LANE, _cells(loose)))
    return BoardView(
        columns=tuple(
            BoardColumn(status, title) for status, title in BOARD_COLUMN_TITLES.items()
        ),
        lanes=tuple(lanes),
        lane_cards=_cells(item for item in state.items if is_lane_card(item)),
        cards=tuple(
            BoardCard(
                id=item.id,
                title=item_title(item),
                column=item.status,
                epic=item.epic,
                lane_card=is_lane_card(item),
                size=item.size,
                tag=item.tag,
            )
            for item in sorted(state.items, key=board_order)
        ),
    )


def board_json(
    state: TodoState, unlinked: int, missing: int, snapshot: ReleaseSnapshot
) -> str:
    """The board view as the JSON that `todo board` prints."""
    view = board_view(state)
    body = {
        "columns": [{"status": c.status, "title": c.title} for c in view.columns],
        "lanes": [
            {
                "epic": lane.epic,
                "title": lane.title,
                "cells": {status: list(ids) for status, ids in lane.cells.items()},
            }
            for lane in view.lanes
        ],
        "lane_cards": {status: list(ids) for status, ids in view.lane_cards.items()},
        "cards": [
            {
                "id": card.id,
                "title": card.title,
                "column": card.column,
                "epic": card.epic,
                "lane_card": card.lane_card,
                "size": card.size,
                "tag": card.tag,
            }
            for card in view.cards
        ],
        "release": release_json(state, snapshot),
        "delivery": {"unlinked": unlinked, "missing": missing},
    }
    return json.dumps(body, ensure_ascii=False)


def release_json(state: TodoState, snapshot: ReleaseSnapshot) -> dict[str, object]:
    """The release section of the board JSON: the candidate, Done, the history by release, and the cards that could
    not be verified. Each list holds card ids in the board's order."""
    ids: dict[ReleaseView, list[str]] = {view: [] for view in ReleaseView}
    history: dict[str, list[str]] = {}
    for item in state.items:
        view = snapshot.views.get(item.id)
        if view is None:
            continue
        ids[view].append(item.id)
        first = snapshot.released_by.get(item.id)
        if view == ReleaseView.HISTORY and first is not None:
            history.setdefault(first.name, []).append(item.id)
    latest = snapshot.latest
    return {
        "tag": latest.name if latest else None,
        "previous": snapshot.previous.name if snapshot.previous else None,
        "range": f"{latest.name}..HEAD" if latest else None,
        "commits": snapshot.commits,
        "candidate": ids[ReleaseView.CANDIDATE],
        "done": ids[ReleaseView.DONE],
        "history": history,
        "could_not_verify": ids[ReleaseView.COULD_NOT_VERIFY],
    }


def lane_card_texts(
    items: Sequence[TodoItem], lanes: Mapping[str, LaneFacts], now: float
) -> dict[str, str]:
    """The live text of each lane card: the lane's facts, or the statement that it is gone."""
    return {
        item.id: lane_live_text(lanes[item.who], now)
        if item.who in lanes
        else LANE_GONE
        for item in items
    }


def live_lane_cards(repo: Repo, state: TodoState) -> dict[str, str]:
    items = _lane_items(state)
    if not items:
        return {}
    trunk = repository_trunk(repo.main)
    lanes = {
        facts.branch: facts for facts in _lane_list(repo, trunk) if facts.under_lanes
    }
    return lane_card_texts(items, lanes, time.time())


def _live_is_current(path: Path, text: str, has_live: bool) -> bool:
    current = path.read_text(encoding="utf-8")
    return current == text if has_live or LIVE_BEGIN in current else True


def export_backlog(
    directory: Path, state: TodoState, live: Mapping[str, str] | None = None
) -> int:
    """Bring the Backlog.md task files in line with the todo and touch only the files that
    differ, so a running board keeps its connection. The done items beyond the newest
    DONE_ON_BOARD go to the completed shelf, off the board. Returns the item count."""
    live = live or {}
    root = directory / BACKLOG_DIR
    shelves = {name: root / name for name in (TASKS_DIR, COMPLETED_DIR)}
    for row in ("board.kanban.backlog.tasks", "board.kanban.backlog.completed"):
        (root / LOCATIONS.segment(row)).mkdir(parents=True, exist_ok=True)
    config = root / "config.yml"
    if (
        not config.exists()
        or config.read_text(encoding="utf-8") != backlog_config_text()
    ):
        config.write_text(backlog_config_text(), encoding="utf-8")
    finished = sorted(
        (item for item in state.items if item.status == Status.DONE),
        key=lambda item: item.id,
        reverse=True,
    )
    off_board = {item.id for item in finished[DONE_ON_BOARD:]}
    existing = read_backlog_cards(directory)
    drafted = draft_titles(directory)
    wanted = {backlog_task_number(item.id) for item in state.items}
    for number, card in existing.items():
        if number not in wanted and card.path is not None:
            card.path.unlink()
    for item in state.items:
        shelf = shelves[COMPLETED_DIR if item.id in off_board else TASKS_DIR]
        card = existing.get(backlog_task_number(item.id))
        if card is None and item_title(item) in drafted:
            continue
        text = backlog_task_text(item, live.get(item.id, ""))
        if card is not None and (
            _is_parked(card)
            or (
                card.path is not None
                and card.path.parent == shelf
                and _card_key(card) == _card_key(card_for_item(item))
                and _live_is_current(card.path, text, item.id in live)
            )
        ):
            continue
        name = card.path.name if card and card.path else backlog_task_file_name(item)
        (shelf / name).write_text(text, encoding="utf-8")
        if card is not None and card.path is not None and card.path.parent != shelf:
            card.path.unlink()
    (root / MANIFEST_NAME).write_text(
        "".join(f"{line}\n" for line in (MANIFEST_VERSION, *sorted(wanted))),
        encoding="utf-8",
    )
    return len(state.items)


# ── Shell: todo and board CLI ───────────────────────────────────────────────


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _read_source(source: str) -> str:
    if source == "-":
        return sys.stdin.read()
    try:
        return Path(source).read_text(encoding="utf-8")
    except OSError as err:
        raise TodoError(
            refusal_text(
                f"the file {source} cannot be read: {err}",
                "the import takes its entries from this file, and nothing can be imported without them",
                "check the path and its permissions, or pass - to read the entries from standard input",
            )
        ) from err


def _store_todo(home: Path, state: TodoState, repo: Repo) -> None:
    """Save the todo and, once the kanban board exists, bring its files in line."""
    save_todo(home / "todo.json", state)
    if (home / KANBAN_DIR / BACKLOG_DIR / MANIFEST_NAME).exists():
        export_backlog(home / KANBAN_DIR, state, live_lane_cards(repo, state))


TRUNK_ENV: Final = "NWBOARD_TRUNK"


def _checkouts(trunk: Path, branch: str) -> tuple[Path, ...]:
    """The checkouts a delivery's state can be in: the trunk checkout and every lane of the trunk's repository, where a delivery
    runs (ADR-CORE-003 P12, B5.1). The lanes are listed from the repository the trunk names, never from the checkout the board runs in."""
    repo = repo_at(trunk)
    lanes = () if repo is None else _lane_list(repo, branch)
    return (trunk, *(Path(facts.path) for facts in lanes))


def trunk_repo(repo: Repo) -> Path:
    """The git repository a candidate is compared with: NWBOARD_TRUNK, or the checkout the board is in."""
    override = os.environ.get(TRUNK_ENV)
    return Path(override) if override else repo.main


def report_problems(decision: Decision) -> None:
    """Print each problem with what, why and how to stderr; a problem never stops the read."""
    for problem in decision.problems:
        print(
            f"nwboard: {problem.where}\n"
            f"  WHAT: {problem.what}\n"
            f"  WHY: {problem.why}\n"
            f"  HOW: {problem.how}",
            file=sys.stderr,
        )


def _claims_a_card(read: DeliveryRead) -> bool:
    """Only a readable delivery with records and a Card line can move a card, so only it reaches the trunk check."""
    return (
        isinstance(read, Delivery) and read.has_records and isinstance(read.card, Link)
    )


def settled_cards(
    state: TodoState, trunk: Path, branch: str, folders: frozenset[str]
) -> frozenset[str]:
    """The cards whose claimed delivery folder is gone and whose stored commit is an ancestor of the trunk branch: a
    settled fact, which needs no notice. Decided on the commit alone, never on the status text. A card whose folder
    still exists is not settled here; the derivation of its folder decides it."""
    return frozenset(
        item.id
        for item in state.items
        if item.delivery is not None
        and item.delivery not in folders
        and item.commit is not None
        and reachable_from_trunk(trunk, branch, item.commit)
    )


def _cache_key(repository: Path | None) -> str:
    """The containment cache's key for a repository: its path, or the empty key for the trunk alone."""
    return "" if repository is None else str(repository)


def plan_reconcile(
    state: TodoState, repo: Repo, now: str
) -> tuple[TodoState, Decision]:
    """The state with every planned change applied in memory, and the decision that planned it. Writes nothing.

    The derivation reads the runs folder, the schema of each delivery and the trunk; it never writes."""
    trunk = trunk_repo(repo)
    branch = repository_trunk(trunk)
    folders = list_deliveries(_checkouts(trunk, branch))
    reads = tuple(read_delivery(folder) for folder in folders)
    trunk_bad = check_trunk(trunk)
    linked = [read for read in reads if _claims_a_card(read)]
    checks: dict[str, TrunkCheck | Problem] = {}
    for read in reads:
        if not _claims_a_card(read):
            continue
        candidate = candidate_to_check(read)
        if candidate is not None and trunk_bad is None:
            repository = delivery_repository(read.root)
            checks[read.name] = trunk_check(
                trunk, branch, repository, candidate, read.where
            )
    folder_names = frozenset(delivery_name(folder) for folder in folders)
    settled = settled_cards(state, trunk, branch, folder_names)
    cards = tuple(
        CardState(item.id, item.status, item.note, item.delivery, item.id in settled)
        for item in state.items
    )
    decision = decide(cards, reads, checks, trunk_bad, RUN_RECORD_TEXT)
    for change in decision.changes:
        state, _ = set_status(
            state, change.card, change.status, note=change.note, now=now
        )
        state = set_delivery(state, change.card, change.delivery)
    return _stamp_commits(state, linked, checks), decision


def _stamp_commits(
    state: TodoState,
    linked: Sequence[Delivery],
    checks: Mapping[str, TrunkCheck | Problem],
) -> TodoState:
    """Each card whose delivery's accepted candidate is on the trunk carries that candidate's commit. A card that
    already carries one keeps it, so an integrated card gets its commit once, from its own delivery's records."""
    for read in linked:
        check = checks.get(read.name)
        candidate = candidate_to_check(read)
        if not isinstance(check, TrunkCheck) or not check.on_trunk or candidate is None:
            continue
        commit = candidate.removeprefix(CANDIDATE_COMMIT)
        state = replace(
            state,
            items=tuple(
                replace(item, commit=commit)
                if item.delivery == read.name and item.commit is None
                else item
                for item in state.items
            ),
        )
    return state


def reconcile_store(
    home: Path, state: TodoState, repo: Repo, now: str
) -> tuple[TodoState, Decision]:
    """Derive each linked card's status from its delivery records and the trunk, then store the changes.

    Callers hold the store lock for the whole read and write (store_lock), so the state it was given is the state
    it writes over. Only a planned change is written, so a read with nothing new writes no byte. Problems are
    returned for the caller to report, and they move nothing."""
    planned, decision = plan_reconcile(state, repo, now)
    if decision.changes or planned.items != state.items:
        _store_todo(home, planned, repo)
    return planned, decision


def _plan_command(home: Path, repo: Repo) -> int:
    """Print what the reconcile would move and why, and its problems. The store is read, never written."""
    state = load_todo(home / "todo.json") or empty_todo()
    _planned, decision = plan_reconcile(state, repo, _now_iso())
    for change in decision.changes:
        print(
            f"would move {change.card} to {change.status} (from {change.delivery}): {change.note}"
        )
    report_problems(decision)
    print(
        f"plan: {len(decision.changes)} change(s), {len(decision.problems)} problem(s), "
        f"{decision.unlinked} unlinked, {decision.missing} missing; nothing written"
    )
    return 0


def _migrate_command(home: Path, repo: Repo) -> int:
    """Move the items of the first vocabulary once; a second run finds nothing to move and
    writes nothing."""
    text = _read_text(home / "todo.json")
    if text is None:
        print("nothing to migrate: there is no todo file yet")
        return 0
    try:
        obj = json.loads(text)
    except ValueError as err:
        raise TodoError(
            refusal_text(
                f"the todo file is not valid JSON: {err}",
                "the migration reads the cards from the file, and cannot read a file that is not JSON",
                "restore todo.json from a backup, or move it aside, then run nwboard todo migrate again",
            )
        ) from err
    migrated, moved = migrate_stored(obj)
    if moved == 0:
        print("nothing to migrate: every item already has one of the six statuses")
        return 0
    state = todo_from_json(migrated)
    _store_todo(home, state, repo)
    print(f"migrated {moved} item(s) of {len(state.items)}")
    return 0


def _repository_of(
    delivery: str | None, trunk: Path, folders: Mapping[str, Path]
) -> Path | None:
    """The repository a card's commit is read from: its delivery's lane worktree while it exists, else None, so
    the commit is read from the trunk alone. A stored delivery is the feature whose state folder the checkouts hold."""
    if delivery is None:
        return trunk
    folder = folders.get(delivery)
    if folder is None:
        return None
    read = read_delivery(folder)
    root = read.root if isinstance(read, Delivery) else None
    return delivery_repository(root)


def _placement_of(
    trunk: Path,
    tags: Sequence[PublishedTag],
    commit: str,
    repository: Path | None,
    cache: ContainmentCache,
) -> Placement:
    """The placement of a commit: the first published tag that contains it. Containment only grows along the tags, so
    the first one is found by a search; git that cannot read the commit gives could-not-verify."""

    def contains(tag: PublishedTag) -> bool | None:
        known = cache.get(_cache_key(repository), tag.name, commit)
        if known is not None:
            return known
        answer = contains_commit(trunk, tag.name, commit, repository)
        if answer is not None:
            cache.remember(_cache_key(repository), tag.name, commit, answer)
        return answer

    if not tags:
        return Placement.not_released()
    latest = contains(tags[-1])
    if latest is None:
        return Placement.could_not_verify()
    if not latest:
        return Placement.not_released()
    low, high = 0, len(tags) - 1
    while low < high:
        middle = (low + high) // 2
        answer = contains(tags[middle])
        if answer is None:
            return Placement.could_not_verify()
        if answer:
            high = middle
        else:
            low = middle + 1
    return Placement.in_tag(tags[low], tags[-1])


def release_snapshot(
    state: TodoState, repo: Repo, cache: ContainmentCache
) -> ReleaseSnapshot:
    """The release view of the state, read from git and the store; it writes nothing and keeps no boundary. The cache
    belongs to the caller: a git answer it already holds is not asked again."""
    trunk = trunk_repo(repo)
    folders = {
        delivery_name(folder): folder
        for folder in list_deliveries(_checkouts(trunk, repository_trunk(trunk)))
    }
    try:
        tags = PublishedTag.among(published_tag_names(trunk))
    except GitFailed:
        tags = ()
    latest = tags[-1] if tags else None
    previous = tags[-2] if len(tags) > 1 else None
    views: dict[str, ReleaseView] = {}
    released_by: dict[str, PublishedTag] = {}
    for item in state.items:
        if item.status != Status.INTEGRATED:
            continue
        placement = (
            Placement.could_not_verify()
            if item.commit is None
            else _placement_of(
                trunk,
                tags,
                item.commit,
                _repository_of(item.delivery, trunk, folders),
                cache,
            )
        )
        views[item.id] = placement.view
        if placement.tag is not None:
            released_by[item.id] = placement.tag
    commits = commits_between(trunk, latest.name) if latest is not None else None
    return ReleaseSnapshot(latest, previous, commits, views, released_by)


def render_candidate(state: TodoState, snapshot: ReleaseSnapshot) -> str:
    """The release candidate as text for the release notes: its count, the commit range, and each card."""
    candidate = [
        item
        for item in state.items
        if snapshot.views.get(item.id) == ReleaseView.CANDIDATE
    ]
    unverified = snapshot.count(ReleaseView.COULD_NOT_VERIFY)
    if snapshot.latest is None:
        header = (
            f"release candidate: {len(candidate)} card(s), no published release tag yet"
        )
    else:
        header = (
            f"release candidate: {len(candidate)} card(s) after {snapshot.latest.name} "
            f"({snapshot.commits} commit(s), range {snapshot.latest.name}..HEAD)"
        )
    lines = [header, *(f"  {item.id}  {item_title(item)}" for item in candidate)]
    if unverified:
        lines.append(f"not counted, could not verify: {unverified} card(s)")
    return "\n".join(lines)


def _candidate_command(home: Path, repo: Repo) -> int:
    """Print the release candidate: the integrated cards not in the last published tag. Writes nothing."""
    state = load_todo(home / "todo.json") or empty_todo()
    planned, decision = plan_reconcile(state, repo, _now_iso())
    report_problems(decision)
    snapshot = release_snapshot(planned, repo, ContainmentCache())
    print(render_candidate(planned, snapshot))
    return 0


def _migrate_releases_command(home: Path, repo: Repo) -> int:
    """Clear every release number from the phase and epic of the stored cards, once; a second run finds nothing to
    clear and writes nothing."""
    text = _read_text(home / "todo.json")
    if text is None:
        print("nothing to migrate: there is no todo file yet")
        return 0
    try:
        obj = json.loads(text)
    except ValueError as err:
        raise TodoError(
            refusal_text(
                f"the todo file is not valid JSON: {err}",
                "the release migration reads the cards from the file, and cannot read a file that is not JSON",
                "restore todo.json from a backup, or move it aside, then run nwboard todo migrate --releases again",
            )
        ) from err
    items = obj.get("items") if isinstance(obj, dict) else None
    if not isinstance(items, list):
        raise TodoError(
            refusal_text(
                "the todo file is not an object with an items list",
                "the release migration reads the cards from the items list of the file",
                "restore todo.json from a backup, or write it as an object with an items list",
            )
        )
    migrated, moved = migrate_release_numbers(items)
    if moved == 0:
        print("nothing to migrate: no card has a release number as its phase or epic")
        return 0
    state = todo_from_json({**obj, "items": migrated})
    _store_todo(home, state, repo)
    print(f"migrated {moved} item(s) of {len(state.items)}")
    return 0


def _sync_report(decision: Decision) -> int:
    """Print what the reconcile moved; the reconcile itself wrote the store when a card moved."""
    if not decision.changes:
        print("sync: nothing to move")
        return 0
    for change in decision.changes:
        print(
            f"sync: {change.card} moves to {change.status} (from {change.delivery}): {change.note}"
        )
    print(f"sync: {len(decision.changes)} card(s) moved")
    return 0


def _todo_command(
    args: argparse.Namespace, home: Path, repo: Repo, limits: WipLimits
) -> int:
    path = home / "todo.json"
    now = _now_iso()
    try:
        if args.verb == "migrate":
            if getattr(args, "releases", False):
                return _migrate_releases_command(home, repo)
            return _migrate_command(home, repo)
        if args.verb == "plan":
            if getattr(args, "candidate", False):
                return _candidate_command(home, repo)
            return _plan_command(home, repo)
        state = synced_todo(home, load_todo(path), now) or empty_todo()
        state, decision = reconcile_store(home, state, repo, now)
        report_problems(decision)
        if args.verb == "sync":
            return _sync_report(decision)
        pull: list[str] = []
        if args.verb == "list":
            for line in list_lines(
                state,
                done=getattr(args, "done", False),
                query=getattr(args, "filter", ""),
            ):
                print(line)
            return 0
        if args.verb == "board":
            print(
                board_json(
                    state,
                    decision.unlinked,
                    decision.missing,
                    release_snapshot(state, repo, ContainmentCache()),
                )
            )
            return 0
        if args.verb == "export-backlog":
            count = export_backlog(
                Path(args.directory), state, live_lane_cards(repo, state)
            )
            print(f"wrote {count} Backlog.md task file(s) under {args.directory}")
            return 0
        if args.verb == "add":
            state, item = add_item(
                state,
                phase=args.phase,
                text=args.text,
                status=args.status,
                tag=args.tag,
                title=args.title,
                size=args.size,
                now=now,
            )
        elif args.verb == "tag":
            state, item = set_tag(state, args.id, args.value, now=now)
        elif args.verb == "title":
            state, item = set_title(state, args.id, args.value, now=now)
        elif args.verb == "epic":
            _refuse_release_number("epic", args.value)
            state, item = set_epic(state, args.id, args.value, now=now)
        elif args.verb == "size":
            state, item = set_size(state, args.id, args.value, now=now)
        elif args.verb == "retag-from-notes":
            state, changed = retag_from_notes(state, now=now)
            _store_todo(home, state, repo)
            print(f"retagged {changed} item(s) from notes")
            return 0
        elif args.verb in STATUS_VERBS:
            before = state
            state, item = set_status(
                state, args.id, STATUS_VERBS[args.verb], note=args.note, now=now
            )
            pull = [
                *lane_freed_lines(before, state, item.id, limits),
                *(wip_over_lines(state, limits) if args.verb == "start" else []),
            ]
            if args.verb == "start" and args.who:
                state, item = set_who(state, args.id, args.who, now=now)
        elif args.verb == "rm":
            state, removed = remove_item(state, args.id, now=now)
            _store_todo(home, state, repo)
            print(f"removed {format_item(removed)}")
            return 0
        else:
            state = replace_items(
                state, parse_import(_read_source(args.source)), now=now
            )
            _store_todo(home, state, repo)
            for item in state.items:
                print(format_item(item))
            return 0
        _store_todo(home, state, repo)
        print(format_item(item))
        for line in pull:
            print(line)
        return 0
    except TodoError as err:
        print(f"nwboard: {err}", file=sys.stderr)
        return 2


def _hygiene_command(repo: Repo) -> int:
    report = hygiene_report(repo, time.time(), measure_scratch())
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


# ── CLI ─────────────────────────────────────────────────────────────────────


def _flag_default(value: object, *, nested: bool) -> object:
    """Under a subcommand the default is suppressed, so a value given before the
    subcommand is not reset by the subparser."""
    return argparse.SUPPRESS if nested else value


def _add_list_flags(parser: argparse.ArgumentParser, *, nested: bool) -> None:
    parser.add_argument(
        "--done",
        action="store_true",
        default=_flag_default(False, nested=nested),
        help="show finished items",
    )
    parser.add_argument(
        "--filter",
        default=_flag_default("", nested=nested),
        help="substring filter over id, status, text and note",
    )


DELIVERY_HELP: Final = """Deliveries. A delivery is the run record of a feature in the private folder of the trunk or of a lane, with
its REQUEST.md in docs/feature/<feature>/nwexpress of the same checkout; it
moves its card at every todo verb except migrate and plan; `todo plan` prints the move and writes nothing.
The link is the first line of its REQUEST.md, exactly:
  Card: t-NNNN
or, for several cards, one line with their ids separated by ', ':
  Card: t-NNNN, t-MMMM
A workspace with records and no such line is reported as unlinked; a Card line on a later
line is reported with the move that fixes it. A card integrates only on a commit its own
delivery clone holds and reaches from one of its refs.
An integrated card is corrected with `todo backlog ID --note N`; the derivation applies
integrated again while the Card line still claims the card, so remove that line to keep it.
Store writes take <home>/todo.lock; a held lock is waited for 1.5 s, then refused."""


RELEASE_HELP: Final = """Releases. A release is a derived view, not an epic. The release candidate is the integrated
cards whose integration commit is not in the last published release tag (v followed by major, minor and patch
numbers and nothing after). Done holds the cards that tag released; the cards released by earlier tags are the
history view. A card with no integration commit is could-not-verify and sits in neither view. A new tag moves
the boundary by itself. `todo plan --candidate` prints the candidate for the release notes; `todo migrate --releases`
clears the release numbers from the phase and epic of the old cards, once."""


class _BoardParser(argparse.ArgumentParser):
    """The argument parser of the command: a refused argument line says what, why and how, as every other refusal does."""

    def error(self, message: str) -> NoReturn:
        what = f"the command line is not valid: {message}"
        why = "the verb needs the arguments it names, and the command cannot guess them"
        how = "run nwboard --help, or the verb with --help, and give the arguments it shows"
        self.exit(2, f"nwboard: {refusal_text(what, why, how)}\n")


def _parser() -> argparse.ArgumentParser:
    parser = _BoardParser(
        prog="nwboard",
        description="nwboard: the todo, the deliveries and the WIP limits of the project the command runs in.",
        epilog=f"{DELIVERY_HELP}\n\n{RELEASE_HELP}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        metavar="DIR",
        help="the project to read: the git project that holds DIR (default: the working directory)",
    )
    commands = parser.add_subparsers(dest="cmd", required=True)
    todo = commands.add_parser("todo", help="root todo verbs")
    verbs = todo.add_subparsers(dest="verb", required=True)
    add = verbs.add_parser("add", help="add an item")
    add.add_argument("--phase", required=True)
    add.add_argument("--status", default=Status.BACKLOG, choices=TODO_STATUSES)
    add.add_argument("--tag", default="none", choices=TAG_VALUES)
    add.add_argument("--title", default="", help="short title of the card")
    add.add_argument("--size", default="", choices=("", *SIZE_LABELS))
    add.add_argument("text", help="the description of the item")
    for verb in STATUS_VERBS:
        sub = verbs.add_parser(verb, help=f"set status ({STATUS_VERBS[verb]})")
        sub.add_argument("id")
        sub.add_argument(
            "--note",
            default=None,
            help="added after the existing note; an empty value clears the note",
        )
        if verb == "start":
            sub.add_argument("--who", default=None, help="who is working on it")
    tag_verb = verbs.add_parser("tag", help="set the triage tag")
    tag_verb.add_argument("id")
    tag_verb.add_argument("value", choices=TAG_VALUES)
    title_verb = verbs.add_parser("title", help="set the short title of the card")
    title_verb.add_argument("id")
    title_verb.add_argument("value")
    size_verb = verbs.add_parser("size", help="set the estimate of the feature")
    size_verb.add_argument("id")
    size_verb.add_argument("value", choices=("", *SIZE_LABELS))
    epic_verb = verbs.add_parser(
        "epic", help="set the epic of a card; an empty value clears it"
    )
    epic_verb.add_argument("id")
    epic_verb.add_argument("value")
    verbs.add_parser(
        "board",
        help="print the board JSON: columns, lanes, cards, release, delivery counts",
    )
    verbs.add_parser(
        "sync",
        help="reconcile the deliveries into the todo now and print what moved; a timer or an external board calls it",
    )
    plan_verb = verbs.add_parser(
        "plan",
        help="print the changes the delivery reconcile would make, and why; writes nothing",
    )
    plan_verb.add_argument(
        "--candidate",
        action="store_true",
        help="print the release candidate for the release notes instead; writes nothing",
    )
    migrate_verb = verbs.add_parser(
        "migrate",
        help="one-time: move the items of the first vocabulary to the six statuses",
    )
    migrate_verb.add_argument(
        "--releases",
        action="store_true",
        help="one-time: clear release numbers from the phase and epic instead; a second run writes nothing",
    )
    verbs.add_parser(
        "retag-from-notes", help="one-time: move STASERA/DOPO note prefixes into tags"
    )
    rm = verbs.add_parser("rm", help="remove an item")
    rm.add_argument("id")
    imp = verbs.add_parser("import", help="replace all items from a JSON list")
    imp.add_argument("source", help="file path or - for stdin")
    export = verbs.add_parser(
        "export-backlog",
        help="write the todo as Backlog.md task files (a view, regenerated each time)",
    )
    export.add_argument("directory", help="project directory that holds backlog/")
    list_items = verbs.add_parser("list", help="list items grouped by status")
    _add_list_flags(list_items, nested=True)
    commands.add_parser("hygiene", help="print a hygiene report as JSON")
    return parser


KANBAN_REMOVED: Final = (
    "nwboard: WHAT: the command kanban is not part of nwboard any more.\n"
    "  WHY: the web view of the board lives in the separate project nwave-board, which reads\n"
    "       .nwave/board/todo.json read-only; nwboard keeps the card verbs (todo) and the reconcile.\n"
    "  HOW: for the board data run `nwboard todo board` (JSON); for the page run\n"
    "       `nwave-board serve --project <path to this project>` from the nwave-board install.\n"
    "       Realignment of the cards is `nwboard todo sync`."
)


def _run(argv: Sequence[str] | None) -> int:
    tokens = list(sys.argv[1:] if argv is None else argv)
    if tokens[:1] == ["kanban"]:
        print(KANBAN_REMOVED, file=sys.stderr)
        return 2
    parser = _parser()
    args = parser.parse_args(tokens)
    try:
        repo = locate_repo(Path(args.repo_root) if args.repo_root else Path.cwd())
        if args.cmd == "hygiene":
            return _hygiene_command(repo)
        home = board_home(repo)
        limits = read_wip_limits(repo.main)
        if args.cmd == "todo" and args.verb != "plan":
            with store_lock(home):
                return _todo_command(args, home, repo, limits)
        return _todo_command(args, home, repo, limits)
    except TodoError as err:
        print(f"nwboard: {err}", file=sys.stderr)
        return 2
    except WipConfigRefused as refused:
        for defect in refused.defects:
            print(
                f"nwboard: {refusal_text(defect.what, defect.why, defect.how)}",
                file=sys.stderr,
            )
        return 2


def _point_stdout_at_devnull() -> None:
    os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def main(argv: Sequence[str] | None = None) -> int:
    try:
        return _run(argv)
    except BrokenPipeError:
        _point_stdout_at_devnull()
        return 0
