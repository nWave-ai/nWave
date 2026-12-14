"""The removal of the skills a plugin put in a host: which files go, which stay because they changed, from the receipt and what is found.

Pure. A file goes only when the receipt names it and its sha256 still equals the receipt's; a file the receipt names whose bytes
differ stays and is reported; a file that is gone is nothing to delete. A file the receipt does not name is not in the plan at all,
so no removal can reach it.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt


@dataclass(frozen=True)
class SkillRemovalPlan:
    delete: tuple[str, ...]
    keep_changed: tuple[str, ...]
    already_gone: tuple[str, ...]

    @staticmethod
    def decide(
        receipt: SkillReceipt, found: Mapping[str, bytes | None]
    ) -> SkillRemovalPlan:
        delete: list[str] = []
        keep: list[str] = []
        gone: list[str] = []
        for path, sha in receipt.files:
            data = found.get(path)
            if data is None:
                gone.append(path)
            elif hashlib.sha256(data).hexdigest() == sha:
                delete.append(path)
            else:
                keep.append(path)
        return SkillRemovalPlan(tuple(delete), tuple(keep), tuple(gone))
