"""The named cores of the nwdes projections: each prints one section of one document or packet from its view.

A core is a function of (view, pick, spec, context) that returns the printed body of its section. The cores that print a
whole projection (the charter sections, which print the charter projection) live in layout.py, which owns the projections.
The text of each core is the text the nwdes documents and packets printed before the projections; the goldens pin it.
"""

from __future__ import annotations

import shlex
from itertools import groupby
from typing import TYPE_CHECKING, Any

from nwcore.domain.documents.adr.render_adr_list import render_adr_list
from nwcore.domain.documents.field_render import (
    render_field,
    render_resolved_field,
    render_with,
)
from nwcore.domain.documents.path_index import path_index
from nwcore.paths.path_flavour import PathFlavour
from nwcore.text.escaping import escaped
from nwcore.text.fence import fenced, fenced_diff, fenced_exact
from nwcore.text.inline_code import inline
from nwdes import handoff as model
from nwdes.configuration.examine_workspace import WINDOWS_GUARANTEE
from nwdes.projection.setup_words import setup_words
from nwdes.projection.specs import REVIEW_RECORDS


if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from nwcore.domain.flow.render_context import RenderContext


def request(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return fenced(context.facts[view[pick]])


def scope(view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext) -> str:
    scope_in = view["scope_in"]
    scope_out = view["scope_out"]
    if not (scope_in or scope_out):
        return "None.\n"
    return (
        render_field(context.wording, spec, scope_in, context.facts)
        + "\n"
        + render_field(
            context.wording,
            model.PRODUCT.index["scope_out"],
            scope_out,
            context.facts,
        )
    )


def paradigm(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return view[pick] + "\n"


def adr_rows(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return render_adr_list(view[pick])


def examination(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    facts = context.facts
    return render_with(
        context.wording,
        lambda identity: fenced_exact(facts[identity]),
        spec,
        view[pick],
        level=3,
        compact=False,
    )


def fenced_text(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return fenced(view[pick])


def oracle(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return "".join("- Positive:\n" + fenced(text) for text in view["positive"]) + (
        "- Negative:\n" + fenced(view["negative"])
    )


def _labelled(label, text):
    return (
        label + ":\n" + (fenced(text, language="") if text is not None else "None.\n")
    )


def _public_oracle(oracle):
    return "".join(
        _labelled(label, oracle.get(name) if oracle is not None else None)
        for label, name in (
            ("Stimulus", "stimulus"),
            ("Expected", "expected"),
            ("Falsifier", "falsifier"),
        )
    )


def _promise(promise, retired=False):
    body = (
        fenced(promise["text"], language="")
        if promise["kind"] == "Outcome"
        else "".join(
            _labelled(label, promise[name])
            for label, name in (
                ("Title", "title"),
                ("Given", "given"),
                ("When", "when"),
                ("Then", "then"),
            )
        )
    )
    amendment = promise.get("amendment")
    heading = escaped(promise["id"]) + (" (retired)" if retired else "")
    authority_label = "Retired by" if retired else "Authorised by"
    return (
        "### "
        + heading
        + "\n"
        + body
        + (
            _labelled(authority_label, amendment["authority"])
            + _labelled("Reason", amendment["reason"])
            if amendment is not None
            else ""
        )
    )


def _row_obligations(row):
    """What the examiner checks the row against: its lacuna, blocking, isolation and needs.

    A legacy row has no lacuna field and says so; an absent blocking flag is blocking and
    an absent isolated flag is sequential, the defaults the row contract states.
    """
    lacuna = row.get("lacuna")
    needs = row.get("needs")
    return (
        (
            "Lacuna: not recorded\n"
            if lacuna is None
            else "Lacuna:\n" + fenced(lacuna, language="")
        )
        + ("Level: should\n" if row.get("blocking") == "no" else "Level: must\n")
        + ("Run: isolated\n" if row.get("isolated") == "yes" else "Run: in sequence\n")
        + ("" if needs is None else "Needs:\n" + fenced(needs, language=""))
    )


def examine_scope(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    kind, identity = view[pick]
    return (
        "Kind: "
        + kind
        + "\n"
        + ("Id: " + identity + "\n" if identity is not None else "")
    )


def examine_promises(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return (
        "".join(_promise(promise) for promise in view[pick]) or "None.\n"
    ) + "".join(_promise(row, retired=True) for row in view["retired"])


def examine_slices(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return "".join(
        "## Slice "
        + escaped(slice["id"])
        + "\n"
        + _labelled("Observation", slice["observation"])
        + _public_oracle(slice["public_oracle"])
        for slice in view[pick]
    )


def examine_expectations(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return (
        "".join(
            "### "
            + escaped(row["id"])
            + "\n"
            + "Promises: "
            + ", ".join(escaped(identity) for identity in row.get("promises", ()))
            + "\n"
            + fenced(row["text"], language="")
            + _row_obligations(row)
            for row in view[pick]
        )
        or "None.\n"
    )


def _gathering(setup) -> str:
    """The clause that says how evidence is gathered: the probe, the declared suites, or nothing."""
    if setup.commands:
        return " and gather evidence with nwdes examine probe"
    if setup.suites:
        return " and gather evidence with nwdes examine suite"
    return ""


def examine_workspace(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    workspace = view[pick]
    if workspace is None:
        return "None.\n"
    quoted = shlex.quote(workspace.path)
    return (
        workspace.path + "\n"
        "The examiner gathers its own observations here. Read public documents with "
        "nwdes examine read" + _gathering(workspace.setup) + ". Record each "
        "observation through the generated examination recording verbs before citing it.\n"
        "Public projection index:\n"
        + "".join("- " + name + "\n" for name in workspace.index)
        + "Read: nwdes examine read --workspace "
        + quoted
        + " [PATH]\n"
        + setup_words(quoted, workspace.setup)
        + (
            ("Windows guarantee: " + WINDOWS_GUARANTEE + "\n")
            if workspace.flavour is PathFlavour.WINDOWS
            else ""
        )
    )


def _list(label, values):
    return label + ": " + (",".join(values) or "None.") + "\n"


def _targets(rows, paths):
    return "Targets:\n" + (
        "".join(
            _list(change, (paths[row["path"]] for row in group))
            for change, group in groupby(rows, lambda row: row["change"])
        )
        or "None.\n"
    )


def _path_labels(paths) -> dict[str, str]:
    return {path: f"@{index}" for index, path in enumerate(paths, 1)}


def _render_review_slice(slice, paths, wording):
    return (
        "## Slice "
        + escaped(slice["id"])
        + "\n"
        + _labelled("Observation", slice["observation"])
        + _targets(slice["targets"], paths)
        + "Oracle: "
        + (paths[slice["oracle"]] if slice["oracle"] is not None else "None.")
        + "\n"
        + _list("Supports", tuple(paths[path] for path in slice["supports"]))
        + "Verification:\n"
        + (
            render_resolved_field(
                wording,
                model.SLICE_DESIGN.index["verification"],
                slice["verification"],
            )
            if slice["verification"]
            else "None.\n"
        )
        + "Public oracle:\n"
        + (
            _public_oracle(slice["public_oracle"])
            if slice["public_oracle"] is not None
            else "None.\n"
        )
        + "Records:\n"
        + render_resolved_field(
            wording,
            REVIEW_RECORDS,
            slice["records"],
            level=4,
            compact=True,
        )
        + _list(
            "Shared",
            (identity for rows in slice["shared"].values() for identity in rows),
        )
        + "Acceptance: ### "
        + escaped(slice["id"])
        + "\n"
        + slice["acceptance"]
    )


def acceptance_line(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return (
        "Acceptance: "
        + inline(view[pick])
        + "; read via file tool. Rows: locator/owner, covers, obligations.\n"
    )


def review_paths(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    labels = _path_labels(view[pick])
    return path_index(tuple((identity, path) for path, identity in labels.items()))


def shared_line(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    return (
        "Shared records: "
        + inline(view[pick])
        + " ## Shared records; read via file tool.\n"
    )


def review_slices(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    labels = _path_labels(view["paths"])
    return "".join(
        _render_review_slice(slice, labels, context.wording) for slice in view["slices"]
    )


def review_diff(
    view: Mapping[str, Any], pick: str, spec: Any, context: RenderContext
) -> str:
    diff = view[pick]
    return fenced_diff(diff) if diff is not None else "None supplied.\n"


CORES: dict[str, Callable[..., str]] = {
    "request": request,
    "scope": scope,
    "paradigm": paradigm,
    "adr_rows": adr_rows,
    "examination": examination,
    "fenced": fenced_text,
    "oracle": oracle,
    "examine_scope": examine_scope,
    "examine_promises": examine_promises,
    "examine_slices": examine_slices,
    "examine_expectations": examine_expectations,
    "examine_workspace": examine_workspace,
    "acceptance_line": acceptance_line,
    "review_paths": review_paths,
    "shared_line": shared_line,
    "review_slices": review_slices,
    "review_diff": review_diff,
}
