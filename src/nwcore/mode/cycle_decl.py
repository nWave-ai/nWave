"""One [[cycle]] table of an api = 1 workflow, read as a value: the review or examine loop, the role that runs it, the step
an examine cycle binds, the limit key that bounds it and how its findings close.

Read by CycleDecl.read; the kind and the verdict policy are closed sets checked here. Whether the names it uses exist is
decided by role_cycle_rules, once every table is read.
"""

from __future__ import annotations

from dataclasses import dataclass

from nwcore.mode.api_remedy import with_api_remedy
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.mode.toml_values import (
    read_number,
    read_optional_text,
    read_text,
)
from nwcore.result.outcome import Built, Refused


CYCLE_TABLE = "[[cycle]]"
CYCLE_KINDS = ("review", "examine")
VERDICTS_PER_IDENTITY = ("one", "latest-wins")


@dataclass(frozen=True)
class CycleDecl:
    id: str
    kind: str
    role: str
    step: str | None
    limit_key: str
    verdicts_per_identity: str | None
    closes_findings_on: str | None
    finding_min_chars: int | None

    @classmethod
    def read(cls, entry: object) -> Built[CycleDecl] | Refused:
        if type(entry) is not dict:
            return legacy_refusal(f"{CYCLE_TABLE} must be a table")
        id_ = with_api_remedy(
            read_text(entry, "id"), CYCLE_TABLE, "id", "a non-empty string"
        )
        if isinstance(id_, Refused):
            return id_
        where = f"{CYCLE_TABLE} {id_.value}"
        kind = _kind(entry, where)
        if isinstance(kind, Refused):
            return kind
        role = with_api_remedy(read_text(entry, "role"), where, "role", "a role id")
        if isinstance(role, Refused):
            return role
        step = with_api_remedy(
            read_optional_text(entry, "step"), where, "step", "a step id"
        )
        if isinstance(step, Refused):
            return step
        limit_key = with_api_remedy(
            read_text(entry, "limit_key"), where, "limit_key", "a limit-key name"
        )
        if isinstance(limit_key, Refused):
            return limit_key
        verdicts = _verdicts(entry, where)
        if isinstance(verdicts, Refused):
            return verdicts
        closes = with_api_remedy(
            read_optional_text(entry, "closes_findings_on"),
            where,
            "closes_findings_on",
            "green or a step id",
        )
        if isinstance(closes, Refused):
            return closes
        finding_min_chars = with_api_remedy(
            read_number(entry, "finding_min_chars"),
            where,
            "finding_min_chars",
            "a whole number",
        )
        if isinstance(finding_min_chars, Refused):
            return finding_min_chars
        return Built(
            cls(
                id_.value,
                kind.value,
                role.value,
                step.value,
                limit_key.value,
                verdicts.value,
                closes.value,
                finding_min_chars.value,
            )
        )


def _kind(entry: dict, where: str) -> Built[str] | Refused:
    kind = with_api_remedy(
        read_text(entry, "kind"), where, "kind", " or ".join(CYCLE_KINDS)
    )
    if isinstance(kind, Refused) or kind.value in CYCLE_KINDS:
        return kind
    return with_api_remedy(
        legacy_refusal("'kind' must be review or examine"),
        where,
        "kind",
        " or ".join(CYCLE_KINDS),
    )


def _verdicts(entry: dict, where: str) -> Built[str | None] | Refused:
    verdicts = with_api_remedy(
        read_optional_text(entry, "verdicts_per_identity"),
        where,
        "verdicts_per_identity",
        " or ".join(VERDICTS_PER_IDENTITY),
    )
    if isinstance(verdicts, Refused) or verdicts.value is None:
        return verdicts
    if verdicts.value in VERDICTS_PER_IDENTITY:
        return verdicts
    return with_api_remedy(
        legacy_refusal("'verdicts_per_identity' must be one or latest-wins"),
        where,
        "verdicts_per_identity",
        " or ".join(VERDICTS_PER_IDENTITY),
    )
