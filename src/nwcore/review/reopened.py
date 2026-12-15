"""The steps an open finding reopens: the green step, when it is named and a finding waits for it."""

from __future__ import annotations


def reopened(
    green_step: str | None, open_finding_ids: tuple[str, ...]
) -> frozenset[str]:
    if green_step is None or not open_finding_ids:
        return frozenset()
    return frozenset({green_step})
