"""The rules that hold between the [[role]] and [[cycle]] rows of one workflow, and the steps, reads and limit keys they name.

Every defect of one flow is reported in one refusal, in the order the tables give them. The table readers still stop at
their first defect in a row; this module is the only place that reports all of them at once. It holds no limit number:
the values of the catalog are read through LimitKeys, never written here.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.domain.rigor.limit_keys import LimitKeys
from nwcore.result.checks import checked, refuse
from nwcore.result.defect import Defect
from nwcore.result.remedy import Remedy


if TYPE_CHECKING:
    from collections.abc import Sequence

    from nwcore.mode.cycle_decl import CycleDecl
    from nwcore.mode.mode import Mode
    from nwcore.mode.role_decl import RoleDecl
    from nwcore.mode.step_spec import StepSpec
    from nwcore.result.outcome import Built, Refused


ROLE_TABLE = "[[role]]"
CYCLE_TABLE = "[[cycle]]"
WHY_DUPLICATE_ROLE = (
    "cycles name roles by id, so a repeated id makes a reference ambiguous"
)
WHY_DUPLICATE_CYCLE = "a cycle id names one binding of a role, a step and a limit"
WHY_ROLE = "a cycle acts through a role, so the role must be declared for the cycle"
WHY_STEP = "an examine cycle binds the examine step, which records its verdicts"
WHY_VERDICTS = "an examine cycle records one verdict per row, not per identity"
WHY_READS = "a flow reads only the limit keys its [reads] table declares"
WHY_CATALOG = "a key the catalog does not hold has no value for the delivery"
WHY_KIND = "a count key bounds a review cycle and a level key bounds an examine cycle"
WHY_GREEN = "green closes findings only when a step has a command that must pass"
WHY_FINDING = "a minimum finding length applies only to findings that close"
STEP_EXPECTED = "a step id declared with verdict = true"


def check_role_cycle_tables(mode: object, limit_keys: object) -> Built[Mode] | Refused:
    """The mode when every role and cycle agrees with its steps, reads and limit keys; else every defect at once."""
    from nwcore.mode.mode import Mode

    if type(mode) is not Mode or type(limit_keys) is not frozenset:
        return refuse(
            "the role and cycle check takes a built mode and a set of limit keys",
            "the check reads the tables of one mode and the catalog of its limit keys",
            "pass the mode the reader built and the limit-key names of the catalog",
        )
    return checked(mode, _defects(mode, limit_keys))


def _defects(mode: Mode, limit_keys: frozenset[str]) -> tuple[Defect, ...]:
    api = mode.api
    green = mode.green_step()
    role_ids = tuple(role.id for role in api.roles)
    found = [
        *_repeated_ids(api.roles, ROLE_TABLE, WHY_DUPLICATE_ROLE),
        *_repeated_ids(api.cycles, CYCLE_TABLE, WHY_DUPLICATE_CYCLE),
    ]
    for cycle in api.cycles:
        found.extend(_cycle_defects(cycle, mode, role_ids, limit_keys, green))
    return tuple(found)


def _repeated_ids(
    rows: Sequence[RoleDecl | CycleDecl], table: str, why: str
) -> list[Defect]:
    seen: list[str] = []
    found: list[Defect] = []
    for row in rows:
        where = f"{table} {row.id}"
        if row.id in seen:
            found.append(
                _defect(where, "id", "is declared twice", why, "a value declared once")
            )
        seen.append(row.id)
    return found


def _cycle_defects(
    cycle: CycleDecl,
    mode: Mode,
    role_ids: tuple[str, ...],
    limit_keys: frozenset[str],
    green: StepSpec | None,
) -> list[Defect]:
    where = f"{CYCLE_TABLE} {cycle.id}"
    found: list[Defect] = []
    if cycle.role not in role_ids:
        found.append(
            _defect(
                where,
                "role",
                f"names the role {cycle.role}, which no {ROLE_TABLE} declares",
                WHY_ROLE,
                "a role id declared in a [[role]] table",
            )
        )
    if cycle.kind == "examine":
        found.extend(_examine_defects(cycle, mode, where))
    found.extend(_limit_defects(cycle, mode.api.reads, limit_keys, where))
    if cycle.closes_findings_on == "green" and green is None:
        found.append(
            _defect(
                where,
                "closes_findings_on",
                "is green, but no step has a command that must pass",
                WHY_GREEN,
                "a step id, or a flow with a passing command step",
            )
        )
    if cycle.finding_min_chars is not None and cycle.closes_findings_on is None:
        found.append(
            _defect(
                where,
                "closes_findings_on",
                "is missing, but finding_min_chars is set",
                WHY_FINDING,
                "green or a step id",
            )
        )
    return found


def _examine_defects(cycle: CycleDecl, mode: Mode, where: str) -> list[Defect]:
    found: list[Defect] = []
    problem = _step_problem(cycle, mode)
    if problem is not None:
        found.append(_defect(where, "step", problem, WHY_STEP, STEP_EXPECTED))
    if cycle.verdicts_per_identity is not None:
        found.append(
            _defect(
                where,
                "verdicts_per_identity",
                "is set on an examine cycle",
                WHY_VERDICTS,
                "no verdicts_per_identity on an examine cycle",
            )
        )
    return found


def _step_problem(cycle: CycleDecl, mode: Mode) -> str | None:
    if cycle.step is None:
        return "is missing on an examine cycle"
    step = mode.find(cycle.step)
    if step is None:
        return f"names the step {cycle.step}, which no [[step]] declares"
    if not step.verdict:
        return f"names the step {cycle.step}, which has no verdict = true"
    return None


def _limit_defects(
    cycle: CycleDecl,
    reads: tuple[str, ...],
    limit_keys: frozenset[str],
    where: str,
) -> list[Defect]:
    key = cycle.limit_key
    found: list[Defect] = []
    if key not in reads:
        found.append(
            _defect(
                where,
                "limit_key",
                f"names {key}, which [reads] does not list",
                WHY_READS,
                "a key listed in [reads] keys",
            )
        )
    if key not in limit_keys:
        found.append(
            _defect(
                where,
                "limit_key",
                f"names {key}, which the limit-key catalog does not hold",
                WHY_CATALOG,
                "a key of the limit-key catalog",
            )
        )
    section = LimitKeys.section_of(key)
    if section is not None and section != cycle.kind:
        found.append(
            _defect(
                where,
                "limit_key",
                f"names {key}, which belongs to the {section} section",
                WHY_KIND,
                f"a key of the {cycle.kind} section",
            )
        )
    return found


def _defect(where: str, key: str, problem: str, why: str, expected: str) -> Defect:
    return Defect(
        what=f"{where}: key {key} {problem}",
        why=why,
        how=f"set key {key} in {where} to {expected}",
        origin=f"{where} {key}",
        remedy=Remedy(where, key, expected),
    )
