"""The slice plan of a workspace, kept in slices.json beside the other state files of the run.

A workspace without the file declares no slices and reads as it always did. The file is written atomically by the caller,
who holds the journal lock while it decides the change. Each accepted candidate is stored as the identity text it prints
and is read back through nwcore's parser, so a damaged identity refuses the read instead of passing as a candidate.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.storage.atomic_json import read_json, write_json
from nwcore.identity.identity import parse_identity
from nwcore.result.outcome import Built
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.slice_acceptance import SliceAcceptance
from nwexpress.domain.slice_plan import SlicePlan


if TYPE_CHECKING:
    from nwexpress.infrastructure.workspace import Workspace


def read(workspace: Workspace) -> SlicePlan | None:
    try:
        document = read_json(workspace.slices_path)
        if document is None:
            return None
        accepted = []
        # A plan written by slice one holds the titles only: it has no accepted slice yet.
        for item in document.get("accepted", []):
            parsed = parse_identity(str(item["candidate"]))
            if not isinstance(parsed, Built):
                raise ValueError(f"{item['candidate']!r} is not a candidate identity")
            accepted.append(SliceAcceptance(int(item["slice"]), parsed.value))
        return SlicePlan(
            tuple(str(title) for title in document["titles"]), tuple(accepted)
        )
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise Refusal(
            what=f"the slice plan {workspace.slices_path} cannot be read: {error}",
            why="the slices the request declares and the candidate each accepted slice was accepted at are read from that file; a damaged file would review a slice against the wrong candidate",
            how=f"restore {workspace.slices_path} from a copy, or remove it to run the delivery as one slice",
            refusal_id=RefusalId.INPUT_UNREADABLE,
        ) from None


def write(workspace: Workspace, plan: SlicePlan) -> None:
    write_json(
        workspace.slices_path,
        {
            "titles": list(plan.titles),
            "accepted": [
                {"slice": item.slice, "candidate": item.candidate.text}
                for item in plan.accepted
            ],
        },
    )
