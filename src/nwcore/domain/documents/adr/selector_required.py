from __future__ import annotations

from nwcore.domain.documents.adr.adr_add import AdrAdd
from nwcore.domain.documents.adr.adr_defect import adr_defect
from nwcore.domain.documents.adr.adr_rank import adr_rank
from nwcore.domain.documents.adr.body_relation import BodyRelation, body_relation


def selector_required_defects(register, selection, prefix, body, path: str):
    if not isinstance(selection, AdrAdd):
        return ()
    matches = tuple(
        entry.identity.text
        for entry in sorted(register, key=adr_rank)
        if entry.status == "Accepted"
        and entry.identity.prefix == prefix
        and entry.body is not None
        and entry.body[0] == body[0]
        and body_relation(entry.body, body) == BodyRelation.Different
    )
    if not matches:
        return ()
    keys = ", ".join(matches)
    if len(matches) == 1:
        key = matches[0]
        repair = f'To retain the decision, use key: "{key}" with its unchanged body. To replace it, use supersedes: "{key}" with an Accepted successor. For an independent decision, use a distinct title.'
    else:
        retention = " or ".join(f'key: "{key}"' for key in matches)
        replacement = " or ".join(f'supersedes: "{key}"' for key in matches)
        repair = (
            "Choose the intended existing identity explicitly. "
            f"To retain the decision, use {retention} with its unchanged body. "
            f"To replace it, use {replacement} with an Accepted successor. "
            "For an independent decision, use a distinct title."
        )
    return (
        adr_defect(
            "AdrSelectorRequired",
            path,
            f"This selectorless row repeats the title of accepted ADR {keys} but has a different body; a title does not establish identity or supersession.",
            repair,
        ),
    )
