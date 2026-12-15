"""The state of each skill folder of a receipt, from the bytes found in the host: the worst state of its files.

Missing outranks changed and changed outranks installed, so a skill is shown installed only when every file the receipt names is
there with the sha256 the receipt holds. Pure: the receipt and what was found go in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwexpress.domain.plugin_source.host_skill_state import HostSkillState


if TYPE_CHECKING:
    from collections.abc import Mapping

    from nwexpress.domain.plugin_source.skill_receipt import SkillReceipt

_ORDER = (HostSkillState.MISSING, HostSkillState.CHANGED, HostSkillState.INSTALLED)


def skill_states(
    receipt: SkillReceipt, found: Mapping[str, bytes | None]
) -> tuple[tuple[str, HostSkillState], ...]:
    states: dict[str, list[HostSkillState]] = {}
    for path, sha in receipt.files:
        states.setdefault(path.split("/")[0], []).append(
            HostSkillState.of(found.get(path), sha)
        )
    return tuple(
        (skill, next(state for state in _ORDER if state in group))
        for skill, group in sorted(states.items())
    )
