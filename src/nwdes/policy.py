"""The role asks of the design record: nwdes' covers and refusal wording over the generic policy check.

The generic checker in nwcore.domain.policy validates the table shape of policy.toml. This module supplies what is
nwdes': the three covers, the analyses and slice members the record shape enumerates, and every refusal sentence,
which names src/nwdes/policy.toml. Pure: the shell reads policy.toml and passes its text here.
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from nwcore.domain.policy.parse_policy import parse_policy
from nwcore.domain.policy.policy_refusals import PolicyRefusals
from nwcore.domain.policy.policy_spec import PolicySpec
from nwcore.result.defect import Defect


if TYPE_CHECKING:
    from nwcore.domain.policy.policy_entry import PolicyEntry
    from nwcore.domain.policy.record_shape import RecordShape


COVERS = ("target", "design", "slice")
_MEMBER_FIELDS = ("cover", "ask", "shape", "example", "minimum")
_TEXT_FIELDS = ("ask", "shape", "example")


def _defect(path, why, how):
    # Three facts per defect (where, what, how), the same three that Defect carries.
    return Defect("PartInvalid: policy.toml " + path, why, how)


def _not_toml_defect(error):
    return Defect(
        "PartInvalid: policy.toml",
        "The file is not valid TOML: " + str(error),
        "Fix the syntax of src/nwdes/policy.toml.",
    )


def _unknown_table_defect(key):
    return _defect(
        key,
        "Only [member.*] and [role.*] tables are declared.",
        "Remove the table.",
    )


def _not_table_defect(entry: PolicyEntry):
    return _defect(
        entry.path, f"A {entry.kind} is a table.", f"Write [{entry.kind}.NAME]."
    )


def _section_not_table_defect(kind: str, found: object):
    return _defect(
        kind,
        f"[{kind}] holds {found!r} where named tables are declared.",
        f"Write [{kind}.NAME] tables, or remove the [{kind}] value.",
    )


def _not_a_member_defect(entry: PolicyEntry):
    return _defect(
        entry.path,
        f"{entry.name!r} is not a record member of the design shape, so no role can be asked for it.",
        "Name a record member declared in nwdes RECORDS, or remove this table.",
    )


def _no_verb_defect(entry: PolicyEntry):
    return _defect(
        entry.path,
        f"{entry.name!r} has no recording verb, so a role cannot be asked to supply it.",
        "Remove this table, or ask only for members that have a recording verb.",
    )


def _text_problem(entry: PolicyEntry, key: str):
    return _defect(
        f"{entry.path}.{key}",
        "A policy entry states this value as non-empty text.",
        f"Write {key} as a non-empty string in src/nwdes/policy.toml.",
    )


def _minimum_defect(entry: PolicyEntry):
    return _defect(
        entry.path + ".minimum",
        "minimum is a whole number of items, zero or more.",
        "Write minimum = 1 for an item the record must hold, or remove it.",
    )


def _unknown_member_defect(entry: PolicyEntry, key: str):
    return _defect(
        f"{entry.path}.{key}",
        "The policy holds only cover, ask, shape, example and minimum for a member.",
        "Remove the key from src/nwdes/policy.toml.",
    )


def _asks_not_list_defect(entry: PolicyEntry):
    return _defect(
        entry.path + ".asks",
        "asks is a list of member names.",
        'Write asks = ["member", ...] naming members declared in this file.',
    )


def _duplicate_ask_defect(entry: PolicyEntry, item: str):
    return _defect(
        entry.path + ".asks",
        f"{item!r} is listed twice for this role.",
        "List each asked member once.",
    )


def _undeclared_ask_defect(entry: PolicyEntry, item: str):
    return _defect(
        entry.path + ".asks",
        f"{item!r} is not a member declared in this file.",
        "Declare the member under [member.NAME] or remove it from asks.",
    )


def _unknown_role_defect(entry: PolicyEntry, key: str):
    return _defect(
        f"{entry.path}.{key}",
        "A role table holds only asks.",
        "Remove the key from src/nwdes/policy.toml.",
    )


def _cover_value_defect(entry: PolicyEntry):
    cover = entry.table["cover"]
    return _defect(
        entry.path + ".cover",
        f"cover {cover!r} is not one of {', '.join(COVERS)}.",
        "Set cover to target, design or slice, or remove it.",
    )


def _cover_value_defects(entry: PolicyEntry):
    return () if entry.table["cover"] in COVERS else (_cover_value_defect(entry),)


def _cover_analysis_defects(entry: PolicyEntry, analyses):
    if entry.name in analyses:
        return ()
    return (
        _defect(
            entry.path + ".cover",
            f"{entry.name!r} is not an analysis of the not-applicable enum, so no reasoned not-applicable can record it.",
            "Declare cover only on an analysis the record shape enumerates.",
        ),
    )


def _holds_records(entry: PolicyEntry, shape: RecordShape, slice_members) -> bool:
    if entry.table.get("cover") == "slice":
        return entry.name in slice_members
    return shape.is_record_array(entry.name)


def _cover_record_defects(entry: PolicyEntry, shape: RecordShape, slice_members):
    if _holds_records(entry, shape, slice_members):
        return ()
    if entry.table.get("cover") == "slice":
        return (
            _defect(
                entry.path + ".cover",
                f"{entry.name!r} is not a record each slice holds once, so no slice can cover it.",
                "Declare cover slice only on a member that a slice holds as one record.",
            ),
        )
    return (
        _defect(
            entry.path + ".cover",
            f"{entry.name!r} is not a list of records, so no row can cover a target or a design.",
            "Declare cover only on a list of records.",
        ),
    )


def _cover_defects(entry: PolicyEntry, shape: RecordShape, *, analyses, slice_members):
    if not entry.table.get("cover", ""):
        return ()
    return (
        *_cover_value_defects(entry),
        *_cover_analysis_defects(entry, analyses),
        *_cover_record_defects(entry, shape, slice_members),
    )


_REFUSALS = PolicyRefusals(
    not_toml=_not_toml_defect,
    unknown_table=_unknown_table_defect,
    not_table=_not_table_defect,
    section_not_table=_section_not_table_defect,
    not_member=_not_a_member_defect,
    no_verb=_no_verb_defect,
    text=_text_problem,
    minimum=_minimum_defect,
    unknown_member_key=_unknown_member_defect,
    asks_not_list=_asks_not_list_defect,
    duplicate_ask=_duplicate_ask_defect,
    undeclared_ask=_undeclared_ask_defect,
    unknown_role_key=_unknown_role_defect,
)


def parse(text: str, shape, analyses=(), slice_members=()):
    """Parse policy.toml against the shape {member: (has a verb, is a list of records)}."""
    spec = PolicySpec(
        member_table="member",
        role_table="role",
        member_fields=_MEMBER_FIELDS,
        text_fields=_TEXT_FIELDS,
        refusals=_REFUSALS,
        cover_defects=partial(
            _cover_defects, analyses=analyses, slice_members=tuple(slice_members)
        ),
    )
    return parse_policy(text, shape, spec)
