"""The next state of a run: awaiting the answer to a pause, ready with a step, blocked on the needs of a step, or complete.

NextState is the union of the four variants, each declared in its own module: Awaiting, Ready, Blocked and Complete.
"""

from __future__ import annotations

from nwcore.handoff.awaiting import Awaiting
from nwcore.handoff.blocked import Blocked
from nwcore.handoff.complete import Complete
from nwcore.handoff.ready import Ready


NextState = Ready | Blocked | Awaiting | Complete
