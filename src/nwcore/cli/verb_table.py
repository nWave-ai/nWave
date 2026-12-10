"""The verb table: each verb name of the command line bound to the function that runs it. The order is the order the unknown-verb
refusal lists the verbs in."""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.cli.verbs.init_verb import init_verb
from nwcore.cli.verbs.read_verbs import (
    brief_verb,
    help_verb,
    next_verb,
    prompt_verb,
    stale_verb,
    status_verb,
)
from nwcore.cli.verbs.record_verbs import record_verb, replay_verb


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.cli.exit_report import ExitReport
    from nwcore.cli.verb_context import VerbContext


VERBS: dict[str, Callable[[VerbContext], ExitReport]] = {
    "init": init_verb,
    "next": next_verb,
    "record": record_verb,
    "status": status_verb,
    "brief": brief_verb,
    "prompt": prompt_verb,
    "replay": replay_verb,
    "help": help_verb,
    "stale": stale_verb,
}
