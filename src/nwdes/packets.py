"""Public examination and review packets, constructed only after independent checks."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from enum import Enum
from typing import TYPE_CHECKING

from nwcore.configuration import parse_tier
from nwcore.configuration.tiers import REPOSITORY
from nwcore.domain.documents import acceptance_table
from nwcore.domain.documents.fact_references import handoff_fact_references
from nwcore.domain.location.common_locations import COMMON_LOCATIONS
from nwcore.domain.schema.unavailable_input import UnavailableInput
from nwcore.paths.glob_pattern import GlobPattern, matches_any
from nwcore.record.empty import EMPTY
from nwcore.record.record import Record
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwdes import documents
from nwdes import handoff as model
from nwdes.configuration.examine_declaration import EXAMINE_DECLARATION_MODE
from nwdes.configuration.keys import EXAMINE_PUBLIC
from nwdes.projection import layout
from nwdes.projection.cores import examine_expectations
from nwdes.projection.specs import MODEL_SUMMARY, REVIEW_RECORDS


if TYPE_CHECKING:
    from nwcore.examine.workspace.examination_workspace import ExaminationWorkspace


__all__ = ["MODEL_SUMMARY", "REVIEW_RECORDS"]


class PacketKind(Enum):
    Examine = "examine"
    Review = "review"


# The named inputs of each packet kind (t-0862): the one table the read-boundary law reads. A packet reads each named
# input once and writes nothing. A review packet also names the review record of its candidate beside the handoff, the
# earlier rounds its round block derives from (ADR-CORE-004 A7). The record is read whether or not git can read the
# checkout, as the round block needs it inside a worktree; the shell owns that read. The examine kind is not declared
# here yet: inside a worktree it reads prior examination workspaces and writes its own (conflict C1, not in this change).
# The oracle-records input is the oracle review record of each slice that declares an oracle: the could-not-verify
# trailer (t-1133) names the slice whose record is absent.
PACKET_INPUTS: Mapping[PacketKind, tuple[str, ...]] = {
    PacketKind.Review: ("handoff", "diff", "review-record", "oracle-records"),
}


@dataclass(frozen=True)
class PublicExamination:
    """Resolved public-authored fields only: no handoff, private record or facts map."""

    promises: tuple[Record, ...]
    slices: tuple[Record, ...]
    expectations: tuple[Record, ...]
    workspace: "ExaminationWorkspace | None" = None
    charter: Record | None = None
    scope: tuple[str, str | None] = ("Project", None)
    retired: tuple[Record, ...] = ()


@dataclass(frozen=True)
class ReviewPacket:
    slices: tuple[Record, ...]
    diff: str | None
    acceptance_document: str
    architecture_document: str
    paths: tuple[str, ...] = ()


@dataclass(frozen=True)
class _PreparedPacket:
    kind: PacketKind
    handoff: model.Handoff
    diff: str | None
    handoff_argument: str | None = None
    slice_id: str | None = None
    workspace: "ExaminationWorkspace | None" = None
    rewalk: tuple[str, ...] | None = None

    def build(self):
        if self.kind is PacketKind.Examine:
            return Built(
                render_examination(
                    _public_examination(self.handoff, self.workspace, self.rewalk)
                )
            )
        references = handoff_fact_references(self.handoff, (self.diff,))
        handoff = (
            references.project(self.handoff) if references is not None else self.handoff
        )
        text = render_review(
            _review_packet(
                handoff,
                self.diff,
                self.handoff_argument,
                self.slice_id,
            )
        )
        return Built(references.expand(text) if references is not None else text)


_PUBLIC_ORACLE = replace(
    model.PUBLIC_ORACLE,
    members=tuple(
        (name, spec) for name, spec in model.PUBLIC_ORACLE.members if name != "promises"
    ),
)
_NO_HANDOFF = UnavailableInput(model.missing_flag("handoff"))


def _problem(kind, name, why):
    return Defect(
        kind + ": " + name,
        why,
        "Use the packet's named inputs and current expectation ids.",
    )


def _defects(result):
    return result.defects if isinstance(result, Refused) else ()


def _kind(value):
    if value is None:
        return checked(None, (model.missing_flag("kind"),))
    selected = next((kind for kind in PacketKind if kind.value == value), None)
    return (
        Built(selected)
        if selected is not None
        else checked(
            None, (_problem("PartInvalid", "--kind", "Use examine or review."),)
        )
    )


def _expectation_rows(previous):
    if previous is None:
        return _NO_HANDOFF
    part = previous.part("expectations")
    if isinstance(part, UnavailableInput) or part is None:
        return part
    return part.get("rows", ())


def _legacy_charter_problems(previous):
    charter = previous.part("charter") if previous is not None else None
    if not isinstance(charter, Mapping) or charter.get("kind") != "LegacySlices":
        return ()
    return (
        Defect(
            "InconsistentFacts: legacy per-slice charters "
            + ", ".join(charter["slices"]),
            "One charter must cover the complete Feature; legacy slice charters do not establish that scope.",
            "Run nwdes prompt --role nw-product-owner --task charter, then record the feature charter and run nwdes charter close to replace the legacy charters.",
        ),
    )


def examination_problems(previous):
    charter_problems = _legacy_charter_problems(previous)
    rows = _expectation_rows(previous)
    return (
        *charter_problems,
        *(
            (
                _problem(
                    "MissingFact", "expectations", "No expectation set has been fixed."
                ),
            )
            if rows is None
            else ()
        ),
    )


def _prepare(kind, previous, evidence, initial=()):
    problems = (
        *initial,
        *_defects(kind),
        *(_defects(previous.result) if previous is not None else ()),
        *_defects(evidence),
        *(
            examination_problems(previous)
            if isinstance(kind, Built) and kind.value is PacketKind.Examine
            else ()
        ),
    )
    inspected = checked(None, problems)
    if isinstance(inspected, Refused):
        return inspected
    return Built(
        _PreparedPacket(
            kind.value,
            previous.result.value,
            evidence.value,
        )
    )


def _with_handoff_argument(prepared, handoff_argument):
    return (
        prepared
        if isinstance(prepared, Refused)
        else Built(replace(prepared.value, handoff_argument=handoff_argument))
    )


def _diff(flags, data):
    path = flags.get("diff")
    if path is None:
        return Built(None)
    if isinstance(data, UnavailableInput):
        return checked(None, (data.defect,))
    if data is None:
        return checked(
            None,
            (
                _problem(
                    "MissingFact",
                    "--diff " + path,
                    "The named diff file does not exist.",
                ),
            ),
        )
    try:
        return Built(data.decode("utf-8"))
    except UnicodeError as error:
        return checked(
            None, (_problem("InputUnreadable", "--diff " + path, str(error)),)
        )


def prepare_packet(flags, previous, diff):
    """The packet read/produce table over already-read inputs; return refusal or a ready plan."""
    refused = examination_admission(flags)
    if refused:
        return checked(None, refused)
    kind = _kind(flags.get("kind"))
    path = flags.get("handoff")
    missing = (
        (model.missing_flag("handoff"),)
        if path is None
        else (
            _problem(
                "MissingFact",
                "--handoff " + path,
                "The named handoff file does not exist.",
            ),
        )
        if previous is None
        else ()
    )
    admission = tuple(
        _problem(
            "InconsistentFacts",
            "--" + flag,
            f"An examination packet has no {flag} input.",
        )
        for flag in ("diff",)
        if isinstance(kind, Built)
        and kind.value is PacketKind.Examine
        and flags.get(flag)
    )
    return _with_handoff_argument(
        _prepare(
            kind,
            previous if path is not None else None,
            _diff(flags, diff),
            (*missing, *admission),
        ),
        path,
    )


def examine(handoff, observations=(), *, workspace=None, rewalk=None):
    """The examine packet; with ``rewalk`` (A28) only those expectation rows are listed, the others keep their answers."""
    admission = examination_admission({"kind": "examine", "observation": observations})
    if admission:
        return checked(None, admission)
    previous = model.HandoffInput(Built(handoff), handoff._references)
    prepared = _prepare(Built(PacketKind.Examine), previous, Built(None))
    if isinstance(prepared, Refused):
        return prepared
    return replace(prepared.value, workspace=workspace, rewalk=rewalk).build()


def review(
    handoff, observations=(), diff=None, *, handoff_argument=None, slice_id=None
):
    admission = examination_admission({"kind": "review", "observation": observations})
    if admission:
        return checked(None, admission)
    previous = model.HandoffInput(Built(handoff), handoff._references)
    prepared = _prepare(
        Built(PacketKind.Review),
        previous,
        Built(diff),
    )
    if isinstance(prepared, Refused):
        return prepared
    return replace(
        prepared.value, handoff_argument=handoff_argument, slice_id=slice_id
    ).build()


def _resolved(spec, value, facts):
    if value is None:
        return None
    if spec.kind == "text":
        return facts[value]
    if spec.kind == "choice":
        fields = _resolved(spec.index[value[spec.discriminator]], value, facts)
        return Record(
            ((spec.discriminator, value[spec.discriminator]), *fields.items())
        )
    if spec.kind == "array":
        return tuple(_resolved(spec.members[0], child, facts) for child in value)
    if spec.kind == "table":
        return Record(
            (name, _resolved(spec.members[0], child, facts))
            for name, child in value.items()
        )
    if spec.kind == "record":
        return Record(
            (
                *((("id", value["id"]),) if spec.identity else ()),
                *(
                    (name, _resolved(child, value[name], facts))
                    for name, child in spec.members
                    if name in value
                ),
            )
        )
    return value


def _public_slice(handoff, intent):
    identity = intent["id"]
    design = ((handoff.design or EMPTY).get("slices") or EMPTY).get(identity) or EMPTY
    return Record(
        (
            ("id", identity),
            ("observation", handoff.facts[intent["observation"]]),
            (
                "public_oracle",
                _resolved(_PUBLIC_ORACLE, design.get("public_oracle"), handoff.facts),
            ),
        )
    )


def expectation_rows(handoff):
    """The fixed expectation rows of a handoff, resolved to their text, in the order the packet and the writer print them."""
    return _resolved(
        model.EXPECTATIONS.index["rows"],
        (handoff.expectations or EMPTY).get("rows", ()),
        handoff.facts,
    )


def expectation_form(handoff):
    """The fixed expectation form (A26): one block per row with its id, promises, text, lacuna and level."""
    return examine_expectations({"rows": expectation_rows(handoff)}, "rows", None, None)


def _public_examination(handoff, workspace, rewalk=None):
    product = handoff.product or EMPTY
    rows = _resolved(
        model.EXPECTATIONS.index["rows"],
        (handoff.expectations or EMPTY).get("rows", ()),
        handoff.facts,
    )
    if rewalk is not None:
        walked = frozenset(rewalk)
        rows = tuple(row for row in rows if row["id"] in walked)
    return PublicExamination(
        _resolved(
            model.PRODUCT.index["promises"], product.get("promises", ()), handoff.facts
        ),
        tuple(_public_slice(handoff, intent) for intent in product.get("slices", ())),
        rows,
        workspace,
        _resolved(model.CHARTER, handoff.charter, handoff.facts),
        (handoff.scope.kind, getattr(handoff.scope, "id", None)),
        retired=_resolved(
            model.PRODUCT.index["retired"], product.get("retired", ()), handoff.facts
        ),
    )


def _review_slice(handoff, intent):
    identity = intent["id"]
    design = ((handoff.design or EMPTY).get("slices") or EMPTY).get(identity) or EMPTY
    return Record(
        (
            ("id", identity),
            ("observation", handoff.facts[intent["observation"]]),
            (
                "targets",
                tuple(
                    Record((("path", row["path"]), ("change", row["change"])))
                    for row in design.get("targets", ())
                ),
            ),
            ("oracle", design.get("oracle")),
            ("supports", design.get("supports", ())),
            ("verification", model.slice_verification(handoff.design, identity)),
            (
                "public_oracle",
                _resolved(_PUBLIC_ORACLE, design.get("public_oracle"), handoff.facts),
            ),
            (
                "records",
                _resolved(
                    REVIEW_RECORDS, design.get("records") or EMPTY, handoff.facts
                ),
            ),
            (
                "shared",
                Record(
                    (name, tuple(row["id"] for row in rows))
                    for name, rows in (
                        (model.project_design(handoff.design, identity) or EMPTY).get(
                            "shared"
                        )
                        or EMPTY
                    ).items()
                ),
            ),
            (
                "acceptance",
                acceptance_table.acceptance_rows(
                    documents.ACCEPTANCE_SCHEMA, handoff.acceptance.get(identity, ())
                ),
            ),
        )
    )


def _review_packet(handoff, diff, handoff_argument=None, slice_id=None):
    slices = tuple(
        _review_slice(handoff, intent)
        for intent in (handoff.product or EMPTY).get("slices", ())
        if slice_id is None or intent["id"] == slice_id
    )
    paths = tuple(
        dict.fromkeys(
            path
            for slice in slices
            for path in (
                *(row["path"] for row in slice["targets"]),
                slice["oracle"],
                *slice["supports"],
            )
            if path is not None
        )
    )
    return ReviewPacket(
        slices,
        diff,
        documents.acceptance_document(handoff.scope, handoff_argument),
        documents.architecture_document(handoff.scope, handoff_argument),
        paths,
    )


def _examination_view(packet: PublicExamination) -> dict:
    return {
        "scope": packet.scope,
        "promises": packet.promises,
        "retired": packet.retired,
        "slices": packet.slices,
        "charter": packet.charter,
        "expectations": packet.expectations,
        "workspace": packet.workspace,
    }


def _review_view(packet: ReviewPacket) -> dict:
    return {
        "acceptance_document": packet.acceptance_document,
        "paths": packet.paths,
        "architecture_document": packet.architecture_document,
        "slices": packet.slices,
        "diff": packet.diff,
    }


def render_examination(packet: PublicExamination):
    return layout.render_packet(
        "examine-packet", _examination_view(packet), documents.FIELD_WORDING
    )


def render_review(packet: ReviewPacket):
    return layout.render_packet(
        "review-packet", _review_view(packet), documents.FIELD_WORDING
    )


# the committed configuration whose examine.public declares public prose beyond the defaults
CONFIG_FILE = "/".join(COMMON_LOCATIONS.segments("configuration.file"))


def self_gathered(flag):
    return Defect(
        "SelfGatheredEvidence: " + flag,
        "The examiner gathers its own evidence in the examination workspace; "
        "the reviewer gathers its own evidence at the reviewed commit; the host supplies none.",
        "Rebuild without "
        + flag
        + "; gather and record your own observations through the role's recording verbs.",
    )


def examination_admission(flags):
    names = ("--observation",) if flags.get("observation") else ()
    return tuple(
        self_gathered(name)
        for name in dict.fromkeys(
            (
                *names,
                *(
                    ("--root-context",)
                    if flags.get("kind") == "examine"
                    and flags.get("root_context") is not None
                    else ()
                ),
            )
        )
    )


def public_entries(listing, patterns):
    return tuple(
        (name, metadata.split()[2])
        for row in listing.decode("utf-8", "surrogateescape").split("\0")
        if row
        for metadata, name in (row.split("\t", 1),)
        if matches_any(name, patterns)
    )


def public_declaration(text):
    """The public patterns HEAD's configuration declares, or the first defect.

    An absent configuration or an absent examine key declares none, so the defaults apply alone. The text is parsed by
    the one configuration parser in the examine declaration mode; every defect keeps the InputUnreadable kind.
    """
    if text is None:
        return Built(())
    reading = parse_tier(EXAMINE_DECLARATION_MODE, REPOSITORY, CONFIG_FILE, text)
    defects = tuple(
        Defect(
            f"InputUnreadable: examine.public in {CONFIG_FILE} at HEAD",
            defect.why,
            defect.how,
        )
        for defect in reading.defects
    )
    if defects:
        return checked(None, defects)
    public = reading.values.get(EXAMINE_PUBLIC)
    if public is None:
        return Built(())
    return Built(tuple(GlobPattern(entry) for entry in public))


def working_tree_declaration(text):
    """The public patterns the working tree's configuration declares: none when the file is absent or cannot be read.

    A working-tree text that does not parse declares nothing here; the readers of the project tier report its defect.
    """
    declared = public_declaration(text)
    return declared.value if isinstance(declared, Built) else ()
