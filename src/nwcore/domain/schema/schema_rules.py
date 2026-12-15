"""The vocabulary a schema engine is configured with: identity grammar, leaf grammars and remedy wording.

The engine names no step, role or tool. Its caller supplies every literal the checks read: the identity letters, the
fact kind, the leaf kinds with their grammar, and each remedy text a refusal carries.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property

from nwcore.domain.schema.spec import Spec


@dataclass(frozen=True)
class SchemaRules:
    identity: re.Pattern
    fact_kind: str
    fact_identity: re.Pattern
    invalid_text: re.Pattern
    line_boundary: re.Pattern
    default_how: str
    fact_how: str
    reference_how: str
    table_how: str
    invented_identity: str
    invented_how: str
    retained_parent_how: str
    observation_word: str
    observation_field: str
    dependency_field: str
    slice_kind: str
    slice_groups: tuple[str, ...]
    content_keyed: frozenset[str]
    reference: Spec
    text_leaves: Mapping
    spellings: Mapping

    @cached_property
    def text_kinds(self) -> frozenset[str]:
        """The kinds whose value is a string: the text kinds and the grammar-checked leaf kinds."""
        return frozenset(("text", "line", "command", "string")) | frozenset(
            self.text_leaves
        )

    @cached_property
    def passthrough_kinds(self) -> frozenset[str]:
        """The leaf kinds a build keeps as the value it was given, interning nothing."""
        return (
            frozenset(("line", "command", "string", "enum"))
            | frozenset(self.text_leaves)
            | frozenset(self.spellings)
        )
