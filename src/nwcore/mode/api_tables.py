"""The top-level tables of the api = 1 form: [reads] keys, [[template]] and [[document]], as ADR-CORE-001 section 8.4 declares them.

S7 keeps these values on the Mode and reads them in no verb: what a template or a document does is decided by the second
mode and its registered Judge. An empty ApiTables is what a legacy workflow carries.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nwcore.mode.api_remedy import with_api_remedy
from nwcore.mode.cycle_decl import CYCLE_TABLE, CycleDecl
from nwcore.mode.key_sets import API_CYCLE_KEYS, API_ROLE_KEYS
from nwcore.mode.legacy_refusal import legacy_refusal
from nwcore.mode.role_decl import ROLE_TABLE, RoleDecl
from nwcore.mode.toml_values import (
    read_only_keys,
    read_optional_text,
    read_tables,
    read_text,
    read_texts,
)
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.mode.api_form import ApiForm
    from nwcore.mode.check_decl import CheckDecl
    from nwcore.mode.document_entry import DocumentDecl
    from nwcore.mode.judge_decl import JudgeDecl
    from nwcore.mode.template_entry import TemplateDecl


TEMPLATE_KEYS = frozenset({"id", "syntax", "file", "appendices"})
DOCUMENT_KEYS = frozenset(
    {
        "id",
        "kind",
        "consumes",
        "history",
        "findings",
        "facts",
        "renderer",
        "path_template",
        "marker",
        "adopt",
    }
)
READS_KEYS = frozenset({"keys"})


@dataclass(frozen=True)
class ApiTables:
    reads: tuple[str, ...] = ()
    templates: tuple[TemplateDecl, ...] = ()
    documents: tuple[DocumentDecl, ...] = ()
    steps: tuple[tuple[str, ApiForm], ...] = ()
    checks: tuple[CheckDecl, ...] = ()
    judges: tuple[JudgeDecl, ...] = ()
    roles: tuple[RoleDecl, ...] = ()
    cycles: tuple[CycleDecl, ...] = ()

    def form_of(self, step_id: str) -> ApiForm:
        from nwcore.mode.api_form import ApiForm

        return next((form for key, form in self.steps if key == step_id), ApiForm())


def read_api_tables(top: dict[str, Any]) -> Built[ApiTables] | Refused:
    """The three top-level tables of the api form; each is read only when the workflow declares api = 1."""
    reads = _read_reads(top)
    if isinstance(reads, Refused):
        return reads
    templates = _read_templates(top)
    if isinstance(templates, Refused):
        return templates
    documents = _read_documents(top)
    if isinstance(documents, Refused):
        return documents
    roles = read_roles(top)
    if isinstance(roles, Refused):
        return roles
    cycles = read_cycles(top)
    if isinstance(cycles, Refused):
        return cycles
    return Built(
        ApiTables(
            reads=reads.value,
            templates=templates.value,
            documents=documents.value,
            roles=roles.value,
            cycles=cycles.value,
        )
    )


LIST_OF_STRINGS = "a list of strings"
NON_EMPTY_TEXT = "a non-empty string"
TEMPLATE_TABLE = "[[template]]"
DOCUMENT_TABLE = "[[document]]"


def _read_reads(top: dict[str, Any]) -> Built[tuple[str, ...]] | Refused:
    if "reads" not in top:
        return Built(())
    table = top["reads"]
    keys = with_api_remedy(
        read_only_keys(table, READS_KEYS, "[reads]"),
        "[reads]",
        "",
        "a table with the key keys",
    )
    if isinstance(keys, Refused):
        return keys
    return with_api_remedy(
        read_texts(table, "keys"), "[reads]", "keys", LIST_OF_STRINGS
    )


def _read_templates(top: dict[str, Any]) -> Built[tuple[TemplateDecl, ...]] | Refused:
    entries = with_api_remedy(
        read_tables(top, "template"),
        "top level",
        "template",
        "an array of [[template]] tables",
    )
    if isinstance(entries, Refused):
        return entries
    return _collect_each(entries.value, TEMPLATE_TABLE, TEMPLATE_KEYS, _template)


def _template(entry: dict[str, Any]) -> Built[TemplateDecl] | Refused:
    from nwcore.mode.template_entry import TemplateDecl

    id_ = with_api_remedy(read_text(entry, "id"), TEMPLATE_TABLE, "id", NON_EMPTY_TEXT)
    if isinstance(id_, Refused):
        return id_
    syntax = with_api_remedy(
        read_optional_text(entry, "syntax"), TEMPLATE_TABLE, "syntax", NON_EMPTY_TEXT
    )
    if isinstance(syntax, Refused):
        return syntax
    file_ = with_api_remedy(
        read_optional_text(entry, "file"), TEMPLATE_TABLE, "file", NON_EMPTY_TEXT
    )
    if isinstance(file_, Refused):
        return file_
    appendices = with_api_remedy(
        read_texts(entry, "appendices"), TEMPLATE_TABLE, "appendices", LIST_OF_STRINGS
    )
    if isinstance(appendices, Refused):
        return appendices
    return Built(
        TemplateDecl(
            id=id_.value,
            syntax=syntax.value,
            file=file_.value,
            appendices=appendices.value,
        )
    )


def _read_documents(top: dict[str, Any]) -> Built[tuple[DocumentDecl, ...]] | Refused:
    entries = with_api_remedy(
        read_tables(top, "document"),
        "top level",
        "document",
        "an array of [[document]] tables",
    )
    if isinstance(entries, Refused):
        return entries
    return _collect_each(entries.value, DOCUMENT_TABLE, DOCUMENT_KEYS, _document)


def _document(entry: dict[str, Any]) -> Built[DocumentDecl] | Refused:
    from nwcore.mode.document_entry import DocumentDecl

    id_ = with_api_remedy(read_text(entry, "id"), DOCUMENT_TABLE, "id", NON_EMPTY_TEXT)
    if isinstance(id_, Refused):
        return id_
    texts: dict[str, str | None] = {}
    for key in (
        "kind",
        "history",
        "findings",
        "renderer",
        "path_template",
        "marker",
        "adopt",
    ):
        value = with_api_remedy(
            read_optional_text(entry, key), DOCUMENT_TABLE, key, NON_EMPTY_TEXT
        )
        if isinstance(value, Refused):
            return value
        texts[key] = value.value
    consumes = with_api_remedy(
        read_texts(entry, "consumes"), DOCUMENT_TABLE, "consumes", LIST_OF_STRINGS
    )
    if isinstance(consumes, Refused):
        return consumes
    facts = with_api_remedy(
        read_texts(entry, "facts"), DOCUMENT_TABLE, "facts", LIST_OF_STRINGS
    )
    if isinstance(facts, Refused):
        return facts
    return Built(
        DocumentDecl(
            id=id_.value,
            kind=texts["kind"],
            consumes=consumes.value,
            history=texts["history"],
            findings=texts["findings"],
            facts=facts.value,
            renderer=texts["renderer"],
            path_template=texts["path_template"],
            marker=texts["marker"],
            adopt=texts["adopt"],
        )
    )


def _collect_each(
    entries: list[Any],
    where: str,
    allowed: frozenset[str],
    read: Callable[[dict[str, Any]], Built[Any] | Refused],
) -> Built[tuple[Any, ...]] | Refused:
    values: list[Any] = []
    for entry in entries:
        keys = with_api_remedy(
            read_only_keys(entry, allowed, where),
            where,
            "",
            f"a table with only the keys {', '.join(sorted(allowed))}",
        )
        if isinstance(keys, Refused):
            return keys
        value = read(entry)
        if isinstance(value, Refused):
            return value
        values.append(value.value)
    return Built(tuple(values))


def read_roles(top: object) -> Built[tuple[RoleDecl, ...]] | Refused:
    """The [[role]] rows of the top-level mapping, in file order: never sorted, never deduplicated."""
    entries = _rows(top, "role", "an array of [[role]] tables")
    if isinstance(entries, Refused):
        return entries
    return _collect_each(entries.value, ROLE_TABLE, API_ROLE_KEYS, RoleDecl.read)


def read_cycles(top: object) -> Built[tuple[CycleDecl, ...]] | Refused:
    """The [[cycle]] rows of the top-level mapping, in file order: never sorted, never deduplicated."""
    entries = _rows(top, "cycle", "an array of [[cycle]] tables")
    if isinstance(entries, Refused):
        return entries
    return _collect_each(entries.value, CYCLE_TABLE, API_CYCLE_KEYS, CycleDecl.read)


def _rows(top: object, key: str, expected: str) -> Built[list[Any]] | Refused:
    if not isinstance(top, dict):
        return legacy_refusal("the schema must be a table")
    return with_api_remedy(read_tables(top, key), "top level", key, expected)
