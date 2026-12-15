"""The [[check]] and [[judge]] rows of an api = 1 flow file: their keys, their values and the references between them.

Every defect of the two tables is collected and returned in one refusal, in the order the rows are declared, so the person
fixes them in one pass. A row is checked on its own; a reference to a row that is not declared is a defect of the row that
refers to it. The tables are read only under api = 1, so a legacy flow never reaches this reader.
"""

from __future__ import annotations

from typing import Any

from nwcore.mode.check_decl import CheckDecl
from nwcore.mode.judge_decl import JudgeDecl
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.result.refusal import Refusal


CHECK_TABLE = "[[check]]"
JUDGE_TABLE = "[[judge]]"
CHECK_KEYS = frozenset({"id", "step", "kind", "order", "judge"})
JUDGE_KEYS = frozenset({"id", "reason", "remove_when"})
JUDGE_KIND = "judge"


def read_judge_tables(
    top: dict[str, Any], step_ids: tuple[str, ...]
) -> Built[tuple[tuple[CheckDecl, ...], tuple[JudgeDecl, ...]]] | Refused:
    defects: list[Defect] = []
    judges, judge_ids = _read_judges(top.get("judge", []), defects)
    checks, orders = _read_checks(top.get("check", []), step_ids, judge_ids, defects)
    defects.extend(_shared_orders(orders))
    if defects:
        return Refused(Refusal(defects[0], tuple(defects[1:])))
    return Built((checks, judges))


def _read_judges(
    entries: Any, defects: list[Defect]
) -> tuple[tuple[JudgeDecl, ...], frozenset[str]]:
    if not isinstance(entries, list):
        defects.append(_not_an_array(JUDGE_TABLE))
        return (), frozenset()
    judges: list[JudgeDecl] = []
    ids: set[str] = set()
    for index, entry in enumerate(entries, start=1):
        where = _where(JUDGE_TABLE, index, entry)
        _unknown_keys(entry, JUDGE_KEYS, where, defects)
        id_ = _text(
            entry,
            "id",
            where,
            defects,
            "an id names the row, and a row without one cannot be matched",
        )
        reason = _text(
            entry,
            "reason",
            where,
            defects,
            "a judge without a reason cannot be reviewed",
        )
        remove_when = _text(
            entry,
            "remove_when",
            where,
            defects,
            "a judge without its removal condition never leaves the flow",
        )
        if id_ is not None and id_ in ids:
            defects.append(_duplicate(JUDGE_TABLE, id_, index))
            continue
        if id_ is not None:
            ids.add(id_)
        if id_ is not None and reason is not None and remove_when is not None:
            judges.append(JudgeDecl(id_, reason, remove_when))
    return tuple(judges), frozenset(ids)


def _read_checks(
    entries: Any,
    step_ids: tuple[str, ...],
    judge_ids: frozenset[str],
    defects: list[Defect],
) -> tuple[tuple[CheckDecl, ...], tuple[tuple[str, int], ...]]:
    if not isinstance(entries, list):
        defects.append(_not_an_array(CHECK_TABLE))
        return (), ()
    checks: list[CheckDecl] = []
    orders: list[tuple[str, int]] = []
    ids: set[str] = set()
    for index, entry in enumerate(entries, start=1):
        where = _where(CHECK_TABLE, index, entry)
        _unknown_keys(entry, CHECK_KEYS, where, defects)
        id_ = _text(
            entry,
            "id",
            where,
            defects,
            "an id names the row, and a row without one cannot be matched",
        )
        step = _text(
            entry,
            "step",
            where,
            defects,
            "a check runs in a declared step, so the row must name one",
        )
        kind = _text(
            entry, "kind", where, defects, "the kind says which reader runs the check"
        )
        order = _integer(entry, where, defects)
        if kind is not None and kind != JUDGE_KIND:
            defects.append(_wrong_kind(where, kind))
        if step is not None and step not in step_ids:
            defects.append(_unknown_step(where, step, step_ids))
        judge = None
        if kind == JUDGE_KIND:
            judge = _text(
                entry, "judge", where, defects, "a judge check names the judge it runs"
            )
            if judge is not None and judge not in judge_ids:
                defects.append(_undeclared_judge(where, judge))
        if id_ is not None and id_ in ids:
            defects.append(_duplicate(CHECK_TABLE, id_, index))
            continue
        if id_ is not None:
            ids.add(id_)
        if id_ is not None and order is not None:
            orders.append((id_, order))
        if (
            id_ is not None
            and step is not None
            and order is not None
            and judge is not None
            and kind == JUDGE_KIND
        ):
            checks.append(CheckDecl(id_, step, kind, order, judge))
    return tuple(checks), tuple(orders)


def _text(
    entry: dict[str, Any],
    key: str,
    where: str,
    defects: list[Defect],
    why: str,
) -> str | None:
    value = entry.get(key)
    if isinstance(value, str) and value.strip():
        return value
    defects.append(
        Defect(
            what=f"schema is invalid: {where} needs a non-empty '{key}'",
            why=why,
            how=f"give {where} a non-empty '{key}'",
            origin=f"{where} {key}",
        )
    )
    return None


def _integer(entry: dict[str, Any], where: str, defects: list[Defect]) -> int | None:
    value = entry.get("order")
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    defects.append(
        Defect(
            what=f"schema is invalid: {where} needs an integer 'order'",
            why="checks run in the order of their integer, and a value that is not an integer has no place in that order",
            how=f"give {where} an integer 'order', such as 1",
            origin=f"{where} order",
        )
    )
    return None


def _unknown_keys(
    entry: dict[str, Any], allowed: frozenset[str], where: str, defects: list[Defect]
) -> None:
    for key in entry:
        if key not in allowed:
            defects.append(
                Defect(
                    what=f"schema is invalid: {where} has unknown key '{key}'; allowed keys: {', '.join(sorted(allowed))}",
                    why=f"{where} holds only its named keys, so a key outside them would be silently ignored",
                    how=f"remove the key '{key}' from {where}",
                    origin=f"{where} key {key}",
                )
            )


def _where(table: str, index: int, entry: Any) -> str:
    id_ = entry.get("id") if isinstance(entry, dict) else None
    if isinstance(id_, str) and id_.strip():
        return f"{table} '{id_}'"
    return f"{table} row {index}"


def _not_an_array(table: str) -> Defect:
    return Defect(
        what=f"schema is invalid: {table} must be an array of tables",
        why="each row of the table is one declaration, and a value that is not an array of tables declares nothing",
        how=f"write each {table} as its own table header, one per declaration",
        origin=f"{table} not an array",
    )


def _duplicate(table: str, id_: str, index: int) -> Defect:
    return Defect(
        what=f"schema is invalid: two {table} rows share the id '{id_}'",
        why="an id names one row, and two rows with one id cannot both be the row the record runs",
        how=f"give {table} row {index} its own id",
        origin=f"duplicate {table} row {index}",
    )


def _wrong_kind(where: str, kind: str) -> Defect:
    return Defect(
        what=f"schema is invalid: {where} has kind '{kind}'",
        why="only the judge kind exists in this request, and no other kind has a reader yet",
        how=f'set kind of {where} to "judge"',
        origin=f"{where} kind",
    )


def _unknown_step(where: str, step: str, step_ids: tuple[str, ...]) -> Defect:
    return Defect(
        what=f"schema is invalid: {where} names step '{step}', which no [[step]] declares",
        why="a check runs in a declared step, and a step that is not declared is never recorded",
        how=f"name a declared step: {', '.join(step_ids)}",
        origin=f"{where} step",
    )


def _undeclared_judge(where: str, judge: str) -> Defect:
    return Defect(
        what=f"schema is invalid: {where} names judge '{judge}', which no [[judge]] row declares",
        why="a check runs only a judge that a [[judge]] row declares with its reason and its removal condition",
        how=f"declare a [[judge]] row with id '{judge}', or name a declared judge in {where}",
        origin=f"{where} judge",
    )


def _shared_orders(orders: tuple[tuple[str, int], ...]) -> list[Defect]:
    by_order: dict[int, list[str]] = {}
    for id_, order in orders:
        by_order.setdefault(order, []).append(id_)
    return [
        Defect(
            what=f"schema is invalid: checks {', '.join(repr(id_) for id_ in ids)} share order {order}",
            why="two checks with one order have no defined run order, so the record would not say which runs first",
            how=f"give each of {', '.join(ids)} a distinct integer order",
            origin=f"order {order}",
        )
        for order, ids in by_order.items()
        if len(ids) > 1
    ]
