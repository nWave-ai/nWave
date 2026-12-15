"""The effects behind the delivery decision: the files nwexpress writes, the schema a delivery declares, and git.

Every function returns plain values from nwboard.delivery or a Problem; none decides a status. A read that fails
returns the problem for the caller to report, so a failed read moves nothing.
"""

from __future__ import annotations

import json
import os
import subprocess
import tomllib
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any, Final

from nwboard.delivery import (
    CANDIDATE_COMMIT,
    Delivery,
    DeliveryRead,
    Link,
    Packet,
    Problem,
    TrunkCheck,
    Unreadable,
    Verdict,
    candidate_problem,
    card_line_of,
    damaged_problem,
    trunk_problem,
)


if TYPE_CHECKING:
    from collections.abc import Iterable

    from nwcore.review.review_log import ReviewLog


from nwcore.configuration import ConfigurationLocations
from nwexpress.application.feature_document import document_relative_path
from nwexpress.configuration.location_rows import row_name
from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.refusal import Refusal
from nwexpress.infrastructure.run_identity import private_folder


BASELINE_FILE: Final = row_name("git.private.nwexpress.baseline")
GIT_TIMEOUT_S: Final = 20
REQUEST_FILE: Final = row_name("feature.nwexpress.request")
JOURNAL_FILE: Final = row_name("git.private.nwexpress.journal")
REVIEW_FILE: Final = row_name("git.private.nwexpress.review")
SCHEMA_FILE: Final = row_name("git.private.nwexpress.schema")
RUN_RECORD_TEXT: Final = "<private folder of the lane>/" + "/".join(
    LOCATIONS.segments("git.private.nwexpress")
)


class DamagedRecord(Exception):
    """A file of the delivery that cannot be read as the record it holds."""

    def __init__(self, file_name: str, detail: str) -> None:
        super().__init__(detail)
        self.file_name = file_name
        self.detail = detail


class GitFailed(Exception):
    """A git command that could not run or did not succeed, with what it said."""


def list_deliveries(checkouts: Iterable[Path]) -> tuple[Path, ...]:
    """The run record folders of the initialized deliveries in the checkouts: the nwexpress child of each checkout's private
    folder keeps one folder per feature (ADR-CORE-003 Amendment 3, C1 as amended). A checkout whose private folder cannot be
    read holds no delivery the board can read; its own command reports it."""
    found: list[Path] = []
    for checkout in checkouts:
        try:
            private = private_folder(checkout)
        except Refusal:
            continue
        found.extend(
            folder
            for folder in private.joinpath(
                *LOCATIONS.segments("git.private.nwexpress")
            ).glob("*")
            if (folder / SCHEMA_FILE).is_file()
        )
    return tuple(sorted(found))


def delivery_name(folder: Path) -> str:
    """The feature a run record folder belongs to: the delivery's name on the board, which is the folder's name."""
    return folder.name


def decision_of(record: Path) -> Path:
    """The decision folder of a run record: the folder of the feature's REQUEST under the checkout that holds the record,
    given by the nwexpress document rule of that checkout (ADR-CORE-003 Amendment 3, C1). A lane's record sits under its
    worktree's admin folder, whose gitdir file names the lane; the main checkout's sits under .git. A rule the checkout's
    configuration refuses makes the record damaged, so the board reports it and moves nothing."""
    gitdir = record.parents[2] / "gitdir"
    if gitdir.is_file():
        checkout = Path(gitdir.read_text(encoding="utf-8").strip()).parent
    else:
        checkout = record.parents[3]
    home = Path.home()
    try:
        relative = document_relative_path(
            checkout,
            home,
            record.name,
            "request",
            ConfigurationLocations.of(checkout, home=home),
        )
    except Refusal as refusal:
        raise DamagedRecord(REQUEST_FILE, refusal.what) from refusal
    return checkout / PurePosixPath(relative).parent


def read_delivery(folder: Path) -> DeliveryRead:
    where = str(folder)
    try:
        decision = decision_of(folder)
    except DamagedRecord as error:
        return Unreadable(
            where,
            delivery_name(folder),
            (),
            damaged_problem(where, error.file_name, error.detail),
        )
    try:
        card = card_line_of(_request_lines(decision / REQUEST_FILE))
        steps = _journal_steps(folder / JOURNAL_FILE)
        log = _review_log(folder)
        packets, verdicts = _board_records(log)
        green = read_green_step(folder / SCHEMA_FILE, steps, packets, verdicts)
    except DamagedRecord as error:
        claims = _claims_of(decision)
        return Unreadable(
            where,
            delivery_name(folder),
            claims,
            damaged_problem(where, error.file_name, error.detail),
        )
    return Delivery(
        str(decision),
        delivery_name(folder),
        card,
        green,
        steps,
        packets,
        verdicts,
        _root_of(folder),
        floors=_floor_subjects(log),
        current=_standing(folder, log, verdicts),
    )


def _root_of(folder: Path) -> str | None:
    """The toplevel a linked worktree delivery records in baseline.json, or None: no record, no root."""
    try:
        record = json.loads((folder / BASELINE_FILE).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    top = record.get("top") if isinstance(record, dict) else None
    return top if isinstance(top, str) and top else None


def delivery_repository(root: str | None) -> Path | None:
    """The repository a delivery's commits are read from: its lane's worktree root, which the delivery's baseline records,
    while that folder exists; else None. None is the typed absence of a delivery repository: a reclaimed lane keeps no
    commit object of its own, so a commit can only be read from the trunk (ADR-CORE-003 Amendment 3, C2)."""
    if root is not None and Path(root).is_dir():
        return Path(root)
    return None


def published_tag_names(trunk: Path) -> tuple[str, ...]:
    """The names of every tag of the trunk, read from git; the caller decides which are published releases."""
    return tuple(
        line for line in _git(trunk, "tag", "--list").splitlines() if line.strip()
    )


def contains_commit(
    trunk: Path, tag: str, commit: str, repository: Path | None
) -> bool | None:
    """Whether the tag contains the commit's change, by patch: every commit git cherry lists for the commit is an
    equivalent of a commit of the tag, so a cherry-picked change counts. The commit's objects are borrowed read-only
    from the delivery's repository when one exists, else the trunk alone holds them. None when git cannot read the
    commit from either, so the caller reports the card as could-not-verify rather than placing it either way."""
    try:
        borrowed = (
            {"GIT_ALTERNATE_OBJECT_DIRECTORIES": _objects_of(repository)}
            if repository is not None
            else {}
        )
        lines = _git(trunk, "cherry", tag, commit, env=borrowed).splitlines()
    except GitFailed:
        return None
    return all(line.startswith("-") for line in lines)


def reachable_from_trunk(trunk: Path, branch: str, commit: str) -> bool:
    """Whether the commit is an ancestor of the trunk branch's tip, so its history is in the trunk itself and no
    delivery repository is needed. Any git failure is not a proof of reachability, so it answers False."""
    try:
        reached = _git(
            trunk,
            "for-each-ref",
            f"--contains={commit}",
            "--format=%(refname)",
            f"refs/heads/{branch}",
        )
    except GitFailed:
        return False
    return bool(reached.strip())


def commits_between(trunk: Path, tag: str) -> int | None:
    """How many commits the trunk has after the tag, read from git; None when the tag cannot be read."""
    try:
        return int(_git(trunk, "rev-list", "--count", f"{tag}..HEAD").strip())
    except (GitFailed, ValueError):
        return None


def _claims_of(folder: Path) -> tuple[str, ...]:
    try:
        card = card_line_of(_request_lines(folder / REQUEST_FILE))
    except DamagedRecord:
        return ()
    return card.ids if isinstance(card, Link) else ()


def _request_lines(path: Path) -> tuple[str, ...]:
    """The lines of REQUEST.md, or none when the file does not exist."""
    if not path.exists():
        return ()
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise DamagedRecord(REQUEST_FILE, str(error)) from error
    return tuple(text.splitlines())


def _records(path: Path) -> list[dict[str, Any]]:
    """Every non-empty line of a JSON Lines file as an object; a missing file holds no record."""
    if not path.exists():
        return []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise DamagedRecord(path.name, str(error)) from error
    records: list[dict[str, Any]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
        except ValueError as error:
            raise DamagedRecord(
                path.name, f"line {number} is not JSON: {error}"
            ) from error
        if not isinstance(value, dict):
            raise DamagedRecord(path.name, f"line {number} is not an object")
        records.append(value)
    return records


def _journal_steps(path: Path) -> tuple[str, ...]:
    steps: list[str] = []
    for number, record in enumerate(_records(path), start=1):
        step = record.get("step")
        if not isinstance(step, str):
            raise DamagedRecord(path.name, f"record {number} names no step")
        steps.append(step)
    return tuple(steps)


def _review_log(folder: Path) -> ReviewLog:
    """The review log, decoded by the producer's reader alone: a log it refuses is the board's damaged state."""
    from nwexpress.domain.refusal import Refusal
    from nwexpress.infrastructure import review_store
    from nwexpress.infrastructure.workspace import Workspace

    try:
        # The reads here touch the state rows only, which live in the folder: the folder is the workspace's state.
        return review_store.read(Workspace(folder, folder, folder))
    except Refusal as refusal:
        raise DamagedRecord(REVIEW_FILE, refusal.what) from refusal


def _board_records(log: ReviewLog) -> tuple[tuple[Packet, ...], tuple[Verdict, ...]]:
    """The packets and the verdicts of the log, as the board's records."""
    packets = tuple(
        Packet(item.seq, item.journal_records, item.candidate) for item in log.packets
    )
    verdicts = tuple(
        Verdict(item.seq, item.journal_records, item.outcome, item.candidate)
        for item in log.verdicts
    )
    return packets, verdicts


def _floor_subjects(log: ReviewLog) -> tuple[str, ...]:
    """The candidates that carry a danger-floor finding."""
    from nwcore.review.floor_finding import FloorFinding

    return tuple(
        sorted({item.subject for item in log.events if isinstance(item, FloorFinding)})
    )


def _standing(
    folder: Path, log: ReviewLog, verdicts: tuple[Verdict, ...]
) -> bool | None:
    """Whether the log's answers and floor findings still derive an accepted review of the latest verdict's candidate.

    None when no verdict is recorded, or when the log holds no answer for that candidate: nwexpress never records a verdict
    without answers (an incomplete derivation is refused), so such a verdict is read as recorded. Otherwise nwexpress's own
    derivation decides, with the size read by nwexpress's own size reader.
    """
    if not verdicts:
        return None
    candidate = max(verdicts, key=lambda verdict: verdict.seq).candidate
    if not log.answers_for(candidate):
        return None
    from nwexpress.application import review_questions
    from nwexpress.application.rework import derives_accepted
    from nwexpress.infrastructure.workspace import Workspace

    lists = review_questions.lists_for_schema((folder / SCHEMA_FILE).read_bytes())
    return derives_accepted(
        log,
        _declared_size(folder),
        lists,
        production=review_questions.production_of(Workspace(folder, folder, folder)),
    )


def _declared_size(folder: Path) -> str | None:
    """The size in force, read by nwexpress's own size reader, or None when none is declared or none can be read."""
    from nwexpress.domain.refusal import Refusal
    from nwexpress.infrastructure.size_state import current_declaration, size_state
    from nwexpress.infrastructure.workspace import Workspace

    try:
        declaration = current_declaration(size_state(Workspace(folder, folder, folder)))
    except (Refusal, OSError, ValueError):
        return None
    return None if declaration is None else str(declaration.size)


def read_green_step(
    schema: Path,
    steps: tuple[str, ...],
    packets: tuple[Packet, ...],
    verdicts: tuple[Verdict, ...],
) -> str | None:
    """The first step of the schema that declares a required command expected to pass; None when nothing is recorded."""
    if not (steps or packets or verdicts):
        return None
    if not schema.exists():
        raise DamagedRecord(
            SCHEMA_FILE, "the delivery declares no schema to read its green step from"
        )
    try:
        declared = tomllib.loads(schema.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise DamagedRecord(SCHEMA_FILE, str(error)) from error
    for step in declared.get("step", []):
        for field in step.get("field", []):
            if (
                field.get("kind") == "command"
                and field.get("expect") == "pass"
                and field.get("required", True)
            ):
                return str(step["id"])
    return None


def trunk_check(
    trunk: Path, branch: str, clone: Path | None, candidate: str, where: str
) -> TrunkCheck | Problem:
    """Whether the candidate is a commit the delivery's own clone holds and reaches, and every commit of it is on the
    trunk branch by patch equivalence (git cherry), computed from the clone's commits.

    The trunk is read only for its branch head, and its objects are borrowed read-only through
    GIT_ALTERNATE_OBJECT_DIRECTORIES; nothing is fetched and no ref of either repository changes. A commit the clone
    does not hold, or holds but no ref of the clone reaches, is a problem: it never integrates a card."""
    if not candidate.startswith(CANDIDATE_COMMIT):
        return candidate_problem(
            where, candidate, "only a commit can be compared with the trunk"
        )
    sha = candidate[len(CANDIDATE_COMMIT) :]
    try:
        head = _git(
            trunk, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}"
        ).strip()
    except GitFailed as error:
        return candidate_problem(
            where, sha, f"the trunk has no branch {branch}: {error}"
        )
    if clone is None:
        return candidate_problem(
            where,
            sha,
            f"the delivery has no clone or worktree left to hold commit {sha}",
        )
    try:
        _git(clone, "cat-file", "-e", f"{sha}^{{commit}}")
    except GitFailed:
        return candidate_problem(
            where, sha, f"the delivery clone {clone} does not hold commit {sha}"
        )
    try:
        reached = _git(
            clone, "for-each-ref", f"--contains={sha}", "--format=%(refname)"
        )
    except GitFailed as error:
        return candidate_problem(where, sha, str(error))
    if not reached.strip():
        return candidate_problem(
            where,
            sha,
            f"commit {sha} is in the delivery clone but no branch or tag of the clone reaches it",
        )
    try:
        borrowed = {"GIT_ALTERNATE_OBJECT_DIRECTORIES": _objects_of(trunk)}
        lines = _git(clone, "cherry", head, sha, env=borrowed).splitlines()
    except GitFailed as error:
        return candidate_problem(where, sha, str(error))
    return TrunkCheck(head, all(line.startswith("-") for line in lines))


def _objects_of(repository: Path) -> str:
    """The object store of a repository, absolute, for borrowing read-only."""
    return _git(
        repository, "rev-parse", "--path-format=absolute", "--git-path", "objects"
    ).strip()


def check_trunk(trunk: Path) -> Problem | None:
    """None when the trunk is a readable git repository; otherwise the problem to report."""
    try:
        _git(trunk, "rev-parse", "--git-dir")
    except GitFailed as error:
        return trunk_problem(str(trunk), str(error))
    return None


def _git(cwd: Path, *arguments: str, env: dict[str, str] | None = None) -> str:
    try:
        done = subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=GIT_TIMEOUT_S,
            env={**os.environ, **(env or {})},
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise GitFailed(f"git could not run in {cwd}: {error}") from error
    if done.returncode != 0:
        detail = done.stderr.strip() or f"exit status {done.returncode}"
        raise GitFailed(f"git {arguments[0]} in {cwd} failed: {detail}")
    return done.stdout
