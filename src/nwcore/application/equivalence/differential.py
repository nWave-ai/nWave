"""Runs an old and a new subject over generated cases and stops at the first divergence.

Case i of seed s is generated from the generator the caller's factory makes for the key "s:i", so a divergence names a
seed and an index that replay that one case alone.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.application.equivalence.observe import observe
from nwcore.domain.equivalence.difference import Difference
from nwcore.domain.equivalence.divergence import Divergence
from nwcore.domain.equivalence.finding import Finding
from nwcore.domain.equivalence.first_difference import first_difference


if TYPE_CHECKING:
    import random
    from collections.abc import Callable

    from nwcore.application.equivalence.case_generator import CaseGenerator
    from nwcore.domain.equivalence.observed import Observed
    from nwcore.ports.in_process_run_port import InProcessRunPort
    from nwcore.ports.subject import Subject


def differ(  # noqa: PLR0913 - the run reads two subjects, their cases, the seed and the generator factory
    port: InProcessRunPort,
    sides: tuple[Subject, Subject],
    generate: CaseGenerator,
    seed: int,
    cases: int,
    *,
    make_rng: Callable[[str], random.Random],
) -> Divergence | None:
    old, new = sides
    for index in range(cases):
        generated = generate(make_rng(f"{seed}:{index}"))
        if isinstance(generated, Finding):
            return Divergence(seed, index, Difference("case", generated))
        difference = _between(
            observe(port, old, generated, "old"),
            observe(port, new, generated, "new"),
        )
        if difference is not None:
            return Divergence(seed, index, difference)
    return None


def _between(
    left: Observed | Difference, right: Observed | Difference
) -> Difference | None:
    if isinstance(left, Difference):
        return left
    if isinstance(right, Difference):
        return right
    return first_difference(left.observation, right.observation, "old", "new")
