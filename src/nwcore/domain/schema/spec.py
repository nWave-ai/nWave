"""A frozen schema node: its kind, members and the derived facts a checker reads from it."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from nwcore.domain.schema.required_error import RequiredError


def _derive(spec, facts):
    """Set each derived fact on a frozen spec; every value is computed from the declared inputs before the batch."""
    for name, value in facts.items():
        object.__setattr__(spec, name, value)


@dataclass(frozen=True)
class Spec:
    kind: str
    members: tuple = ()
    required: tuple[str, ...] = ()
    identity: str = ""
    minimum: int = 0
    exclusive: tuple[str, ...] = ()
    key_reference: str = ""
    key_shape: str = ""
    discriminator: str = "kind"
    required_error: RequiredError = RequiredError.MissingFact
    total: bool = False
    links: tuple[str, ...] = field(default=(), repr=False)
    index: Mapping = field(init=False, compare=False, repr=False)
    allowed: frozenset[str] = field(init=False, compare=False, repr=False)
    has_ids: bool = field(init=False, compare=False, repr=False)
    id_children: tuple = field(init=False, compare=False, repr=False)
    has_references: bool = field(init=False, compare=False, repr=False)
    reference_fields: tuple[str, ...] = field(init=False, compare=False, repr=False)
    reference_children: tuple = field(init=False, compare=False, repr=False)
    required_fields: tuple[str, ...] = field(init=False, compare=False, repr=False)
    has_table_references: bool = field(init=False, compare=False, repr=False)
    id_kinds: tuple[str, ...] = field(init=False, compare=False, repr=False)
    has_text: bool = field(init=False, compare=False, repr=False)
    text_children: tuple = field(init=False, compare=False, repr=False)

    def __post_init__(self):
        index = dict(self.members) if self.kind in ("record", "choice") else {}
        children = (
            tuple(index.values())
            if index
            else self.members
            if self.kind in ("array", "table")
            else ()
        )
        identities = tuple(
            (name, child) for name, child in index.items() if child.has_ids
        )
        references = tuple(
            (name, child) for name, child in index.items() if child.has_references
        )
        links = tuple(
            name
            for name, child in index.items()
            if self.kind == "record"
            and name in self.links
            and child.kind == "array"
            and child.members[0].kind in ("reference", "string")
        )
        _derive(
            self,
            {
                "index": MappingProxyType(index),
                "required_fields": tuple(
                    name
                    for name in self.required
                    if index[name].kind != "array" or index[name].minimum
                ),
                "allowed": frozenset((*index, *(("id",) if self.identity else ()))),
                "has_text": self.kind == "text"
                or any(child.has_text for child in children),
                "text_children": tuple(
                    (name, child) for name, child in index.items() if child.has_text
                ),
                "id_kinds": tuple(
                    dict.fromkeys(
                        (
                            *((self.identity,) if self.identity else ()),
                            *(kind for child in children for kind in child.id_kinds),
                        )
                    )
                ),
                "has_ids": bool(self.identity)
                or any(child.has_ids for child in children),
                "id_children": identities,
                "has_references": bool(self.key_reference)
                or bool(links)
                or any(child.has_references for child in children),
                "reference_fields": links,
                "reference_children": references,
                "has_table_references": self.kind == "table"
                or any(child.has_table_references for child in children),
            },
        )
