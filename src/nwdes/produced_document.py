"""The decision to place a produced document: its kind, its name, its scope, and the folder it lands in (pure).

A role hands nwdes a document by kind and name; nwdes places it at the folder the kind resolves to. This module decides
whether the request may be placed at all. Location.of judges the kind and the scope: the kind is one the location table
declares, and a feature or epic kind names its own feature or epic while a project kind names none. ProducedDocument.of
adds the name, which is one file name (DocumentName refuses any other value at its constructor). A location query needs
the kind and scope only, so it never names a file. destination_refusal judges the resolved place: a place inside a
managed folder (the project folder, or the folder of one feature or epic) and below it, which holds a name nwdes owns, or
a folder nwdes owns such as runs or drafts, at any depth, is refused; so is the ADR register file. An override can point
a kind anywhere, and this check sees the place it resolves to. Comparison is by path component, so a sibling whose name
only begins the same way (feature-notes beside feature) is not below it. Neither function reads a file, an environment
variable or a configuration tier: the shell reads the folders and passes them in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.domain.documents.adr.filename import parse_adr_filename
from nwcore.domain.location.document_folder import document_kinds
from nwcore.domain.location.document_name import DocumentName
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwdes import documents, handoff
from nwdes.configuration.locations import LOCATIONS
from nwdes.destinations import (
    ACCEPTANCE_BRIEF_FILE,
    ARCHITECTURE_BRIEF_FILE,
    HANDOFF_FILE,
    PRODUCT_BRIEF_FILE,
)


if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


# The kinds whose document belongs to one feature or one epic, and the scope each takes.
SCOPED_KINDS = {"feature": "Feature", "epic": "Epic"}


def owned_names() -> frozenset[str]:
    """The file and folder names nwdes writes itself in a managed folder: the handoff, the briefs and their pages, the
    overview and its page, the run records folder and the drafts folder. Each is read from its owner."""
    briefs = (PRODUCT_BRIEF_FILE, ARCHITECTURE_BRIEF_FILE, ACCEPTANCE_BRIEF_FILE)
    overview = documents.OVERVIEW_NAME
    return frozenset(
        (
            HANDOFF_FILE,
            *briefs,
            *(brief.removesuffix(".md") + ".html" for brief in briefs),
            overview + ".md",
            overview + ".html",
            LOCATIONS.segment("feature.runs"),
            LOCATIONS.segment("feature.drafts"),
        )
    )


def _parts(path: str) -> tuple[str, ...]:
    return tuple(part for part in path.split("/") if part)


def _below(place: tuple[str, ...], folder: Sequence[str]) -> bool:
    """Whether the place lies at or below the folder, by path component."""
    return place[: len(folder)] == tuple(folder)


def _tail(place: str, managed: Mapping[str, str | None]) -> tuple[str, ...] | None:
    """The components of the place below the managed folder that holds it, or None when no managed folder holds it.

    The project folder holds itself and everything below it, the ADR folder included. A feature or epic folder holds
    everything below its identity folder, which is the folder of one feature or one epic under the kind's folder.
    """
    parts = _parts(place)
    product = managed.get("product")
    if product is not None and _below(parts, _parts(product)):
        return parts[len(_parts(product)) :]
    for kind in ("feature", "epic"):
        root = managed.get(kind)
        if root is None:
            continue
        scoped = _parts(root)
        if _below(parts, scoped) and len(parts) > len(scoped) + 1:
            return parts[len(scoped) + 1 :]
    return None


def owned_destination(place: str, managed: Mapping[str, str | None]) -> bool:
    """Whether the resolved place is inside a managed folder and names a file or folder nwdes owns, at any depth."""
    tail = _tail(place, managed)
    return tail is not None and any(part in owned_names() for part in tail)


def register_destination(place: str, adr: str | None) -> bool:
    """Whether the resolved place is an ADR register file: an ADR file name directly in the ADR folder."""
    if adr is None:
        return False
    parent, _, name = place.rpartition("/")
    return parent == adr and parse_adr_filename(documents.ADR_SPECS, name) is not None


def destination_refusal(
    place: str, managed: Mapping[str, str | None], adr: str | None
) -> Built[None] | Refused:
    """The refusal of a resolved place nwdes must not write, or the built absence of one."""
    if owned_destination(place, managed):
        return refuse(
            f"PartInvalid: destination {place!r}",
            "the place is inside a folder nwdes manages and names a file or folder nwdes writes itself, as its own "
            "record; a produced document must not overwrite it, and an override that points a kind there does not "
            "change this",
            "give the document another name, or point its kind at a folder that nwdes does not manage",
        )
    if register_destination(place, adr):
        return refuse(
            f"PartInvalid: destination {place!r}",
            "an ADR file name is a register file of the ADR folder; the register is changed only by the adr verbs",
            "give the document a name that is not an ADR file name, or point its kind at another folder",
        )
    return Built(None)


@dataclass(frozen=True)
class Location:
    """The kind a request names and the scope it takes, without a file name: what a location query needs."""

    kind: str
    scope: handoff.Feature | handoff.Epic | None

    @classmethod
    def of(
        cls,
        kind: str,
        feature: str | None = None,
        epic: str | None = None,
    ) -> Built[Location] | Refused:
        """The location the request names, or the refusal with what, why and how for the first rule it breaks."""
        kinds = document_kinds(LOCATIONS.rows())
        if kind not in kinds:
            return refuse(
                f"PartInvalid: --kind {kind!r}",
                "nWave places no document of this kind; the location table declares only the kinds listed in HOW",
                "use one of "
                + ", ".join(kinds)
                + "; a further kind is a row of the location table",
            )
        scope = _scope(kind, feature, epic)
        if isinstance(scope, Refused):
            return scope
        return Built(cls(kind, scope.value))


@dataclass(frozen=True)
class ProducedDocument:
    kind: str
    name: DocumentName
    scope: handoff.Feature | handoff.Epic | None

    @classmethod
    def of(
        cls,
        kind: str,
        name: str,
        feature: str | None = None,
        epic: str | None = None,
    ) -> Built[ProducedDocument] | Refused:
        """The document the request names, or the refusal with what, why and how for the first rule it breaks."""
        located = Location.of(kind, feature, epic)
        if isinstance(located, Refused):
            return located
        named = DocumentName.of(name)
        if isinstance(named, Refused):
            return named
        return Built(cls(located.value.kind, named.value, located.value.scope))

    def place(self, folder: str) -> str:
        """The path of the document inside the folder its kind resolved to."""
        return folder + "/" + self.name.text


def _scope(kind: str, feature: str | None, epic: str | None):
    """The scope the flags name, checked against the kind: a scoped kind needs its own flag, a project kind takes none."""
    if feature is not None and epic is not None:
        return refuse(
            "PartInvalid: --feature and --epic",
            "one document belongs to one feature or one epic, and both flags were given",
            "give --feature for a feature document or --epic for an epic document, not both",
        )
    flags = {"Feature": ("--feature", feature), "Epic": ("--epic", epic)}
    if kind in SCOPED_KINDS:
        wanted = SCOPED_KINDS[kind]
        flag, identity = flags[wanted]
        if identity is None:
            other = "--epic" if wanted == "Feature" else "--feature"
            return refuse(
                f"MissingFact: {flag} for kind {kind!r}",
                f"a {kind} document is placed in the folder of its own {kind}, which the request does not name",
                f"pass {flag} NAME with the identity of the {kind}; {other} is for the other scoped kind",
            )
        return handoff.build_scope(wanted, identity)
    named = [
        (flag, identity) for flag, identity in flags.values() if identity is not None
    ]
    if named:
        flag, identity = named[0]
        return refuse(
            f"PartInvalid: {flag} {identity!r} on kind {kind!r}",
            f"only the feature and epic kinds belong to one feature or one epic; {kind!r} is a project document",
            f"drop {flag}, or write the document as kind feature or epic",
        )
    return Built(None)
