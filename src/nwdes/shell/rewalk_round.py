"""The re-walk round of a repeated examination: what the next examination walks and what it keeps (ADR-CORE-004 A28).

The rule is nwcore's (nwcore.examine.rewalk). This module reads the facts it needs from the handoff, the rounds record
and git, and renders the packet block and the carried verdicts. It writes nothing; the close writes the record.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.adapters.git_query import git_output
from nwcore.examine import rewalk
from nwcore.git.environment import without_git_variables
from nwcore.result.outcome import Refused
from nwdes import handoff
from nwdes.shell import probe


if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass(frozen=True)
class Round:
    """One examination round: the rows, the earlier published verdicts, the earlier candidate and the re-walk plan."""

    rows: tuple[str, ...]
    previous: Mapping
    previous_candidate: str | None
    plan: rewalk.RewalkPlan
    examinations: int


def changed_paths(repo_root: str, base: str, head: str) -> frozenset[str] | None:
    """The paths the fix changed between the earlier candidate and HEAD; None when git cannot say (undecidable)."""
    listed = git_output(
        repo_root,
        ("diff", "--name-only", base, head),
        environment=without_git_variables(os.environ),
        how="Run from the candidate git checkout with git on PATH; the re-walk set needs the paths the fix changed.",
    )
    if isinstance(listed, Refused):
        return None
    return frozenset(
        line
        for line in listed.value.decode("utf-8", "surrogateescape").splitlines()
        if line
    )


def head_commit(repo_root) -> str | None:
    """The full commit HEAD names, or None when git cannot read it."""
    found = git_output(
        repo_root,
        ("rev-parse", "--verify", "HEAD^{commit}"),
        environment=without_git_variables(os.environ),
        how="Run from the candidate git checkout with git on PATH.",
    )
    if isinstance(found, Refused):
        return None
    return found.value.decode("ascii").strip()


def read(
    repo_root, handoff_path: str, workspaces: str, head: str | None
) -> Round | None:
    """The round the next examination of this scope is part of; None when the handoff cannot be read."""
    try:
        data = Path(handoff_path).read_bytes()
    except OSError:
        return None
    inspected = handoff.inspect_handoff(data)
    if isinstance(inspected.result, Refused):
        return None
    current = inspected.result.value
    rows = tuple(row["id"] for row in (current.expectations or {}).get("rows", ()))
    state = probe.rounds_state(workspaces, handoff_path)
    examinations = (
        0
        if isinstance(state, Refused) or state.value is None
        else state.value.examinations
    )
    previous = handoff.previous_answers(current.examination, current.facts)
    if not previous:
        return Round(rows, {}, None, rewalk.RewalkPlan(rows, ()), examinations)
    earlier = probe.last_candidate(workspaces, handoff_path)
    changed = changed_paths(repo_root, earlier, head) if earlier and head else None
    plan = rewalk.rewalk_plan(rows, previous, handoff.row_evidence(current), changed)
    return Round(rows, previous, earlier, plan, examinations)


def block(current: Round | None) -> str:
    """The packet block of a repeated examination: the kept answers and the re-walk set; empty on a first examination."""
    if current is None or not current.previous:
        return ""
    kept = ", ".join(
        f"{identity} {current.previous[identity].get('verdict')}"
        for identity in current.plan.kept
    )
    walk = ", ".join(current.plan.rewalk)
    return (
        f"\nRE-EXAMINATION {current.examinations + 1}: the earlier examination ran on candidate "
        f"{current.previous_candidate or 'unknown'}.\n"
        f"KEPT (earlier answer, not walked again): {kept or 'none'}\n"
        f"RE-WALK (record a verdict for each of these only): {walk or 'none'}\n"
    )


def entry(
    current: Round | None, head: str | None, outcome: str, published: Mapping
) -> dict:
    """The history entry of one examination: its candidate, its outcome and its re-walk counts (A33)."""
    if current is None or not current.previous:
        rows = len(current.rows) if current is not None else 0
        return {
            "candidate": head,
            "outcome": outcome,
            "re_walked": rows,
            "kept": 0,
            "broke_passed": 0,
        }
    return {
        "candidate": head,
        "outcome": outcome,
        "re_walked": len(current.plan.rewalk),
        "kept": len(current.plan.kept),
        "broke_passed": rewalk.broke_passed(current.previous, published),
    }


def published_examination(path: str) -> dict:
    """The verdicts of the examination published at path, by row id; empty when none is published."""
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    return dict(document.get("examination") or {})


def reader_payload(iterations) -> dict | None:
    """The re-walk history in the shape the examination line reads (A33, X3): one row per counted examination, in order,
    and the count of examinations that closed escalated. None when no examination is counted, so the line says not measured."""
    if not iterations:
        return None
    return {
        "iterations": [
            {
                "re_walked": entry["re_walked"],
                "kept": entry["kept"],
                "broke_passed": entry["broke_passed"],
            }
            for entry in iterations
        ],
        "escalated": sum(1 for entry in iterations if entry["outcome"] == "escalated"),
    }
