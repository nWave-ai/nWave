"""The composition root's binding of the command catalog: the frozen grammar_data module is bound into nwdes.grammar.

The module is generated from grammar.toml by nwdes.shell.generate_grammar_data, so no run reads the TOML source. Nothing
binds at import; the shell entry points call ensure_bound before they read the grammar.
"""

from __future__ import annotations

from nwcore.domain.command_catalog.catalog_labels import CatalogLabels
from nwcore.domain.command_catalog.read_catalog import read_catalog
from nwcore.domain.documents.commit_types import CommitType
from nwcore.result.outcome import Refused
from nwdes import commit_types, grammar, grammar_data


LABELS = CatalogLabels(
    program=grammar.PROGRAM,
    file_name="grammar.toml",
    file_path=grammar.DATA_SOURCE,
)
BINDINGS = {
    "commit_types": ", ".join(kind.value for kind in CommitType),
    "record_type": commit_types.RECORD_TYPE.value,
    "document_type": commit_types.DOCUMENT_TYPE.value,
}


def _causes(refusal):
    return "; ".join(f"{d.what} ({d.why}); {d.how}" for d in refusal.defects)


def bind(document=grammar_data.DOCUMENT):
    """Read the generated catalog document and bind it into nwdes.grammar. A catalog that does not read is a broken
    install, so it raises with every cause."""
    built = read_catalog(document, LABELS, BINDINGS)
    if isinstance(built, Refused):
        raise RuntimeError(_causes(built))
    grammar.bind(built.value)


def ensure_bound():
    """Bind the catalog once, the first time a shell entry point needs the grammar."""
    if not grammar.is_bound():
        bind()
