"""Binds the projections of a flow to the record schemas and the named cores the composition root registers.

Each section takes its member's schema from its projection's record, and its core from the registry by name; a section with
no core prints its member with the shared field printer. A projection's record is one the pack declares, with its members and
their schemas, or one the composition root registers. The reader refuses any other record at load, so binding a read flow
never fails on a name; a projection bound to a name neither source holds is a defect of the caller.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from nwcore.application.flow.project import print_field
from nwcore.domain.flow.bound_projection import BoundProjection
from nwcore.domain.flow.bound_section import BoundSection


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.domain.flow.flow import Flow


def bind_projections(
    flow: Flow,
    records: Mapping[str, Mapping[str, Any]],
    cores: Mapping[str, Callable[..., str]],
) -> dict[str, BoundProjection]:
    members_of = _members_of(flow, records)
    bound: dict[str, BoundProjection] = {}
    for projection in flow.projections:
        if projection.record not in members_of:
            raise ValueError(
                f"WHAT: projection '{projection.id}' names record '{projection.record}', which neither the pack declares nor "
                "the composition root registers. WHY: a projection prints the members of a record, and it has no schema without "
                "one. HOW: declare the record in the flow pack with its members, or register it with its members at the "
                "composition root."
            )
        members = members_of[projection.record]
        sections = sorted(
            (
                section
                for section in flow.sections
                if section.projection == projection.id
            ),
            key=lambda section: section.order,
        )
        bound[projection.id] = BoundProjection(
            projection.id,
            projection.label,
            projection.format,
            tuple(
                BoundSection(
                    heading=section.heading,
                    pick=section.pick,
                    spec=members.get(section.pick),
                    core=cores[section.core] if section.core else print_field,
                )
                for section in sections
            ),
        )
    return bound


def _members_of(
    flow: Flow, registered: Mapping[str, Mapping[str, Any]]
) -> dict[str, Mapping[str, Any]]:
    """Each record's members with the schema each is printed with. The pack's own record wins a shared name, as the reader
    resolves the members a pick may name; a pack record that is not a record of members does not shadow a registered one."""
    declared = {
        record.id: dict(record.spec.members)
        for record in flow.records
        if record.spec.kind == "record"
    }
    return {**registered, **declared}
