"""The declared inputs of one render of a document: the journal records, the findings and the facts read from the file
system. A render reads these three values and nothing else.

Frozen: the inputs cannot change between the read and the render. The facts are the repository-relative paths that
the shell found present; a path absent from them is absent to the render.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar


if TYPE_CHECKING:
    from nwcore.domain.journal.journal import Journal


Findings = TypeVar("Findings")


@dataclass(frozen=True)
class DocumentInputs(Generic[Findings]):
    journal: Journal
    findings: Findings
    facts: frozenset[str]
