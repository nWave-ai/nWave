"""The handoff view: the answers the executor is given, folded in memory from the journal records, a workflow mode and a size.

A shadow leaf: no production code calls it yet. It imports no other repository package, not the journal module, reads no
file, environment variable, clock or process, and stores nothing. Records enter as values with a step name; a pause needs
records that also carry a sequence number, and answers to pauses enter as values with a sequence number.
"""

from nwcore.handoff.awaiting import Awaiting
from nwcore.handoff.blocked import Blocked
from nwcore.handoff.complete import Complete
from nwcore.handoff.edge import Edge
from nwcore.handoff.edge_of import classify_edge
from nwcore.handoff.handoff_view import HandoffView
from nwcore.handoff.next_state import NextState
from nwcore.handoff.order_witness import OrderWitness
from nwcore.handoff.pause import Pause
from nwcore.handoff.pause_answer import PauseAnswer
from nwcore.handoff.ready import Ready
from nwcore.handoff.recorded_step import RecordedStep
from nwcore.handoff.sequenced_step import SequencedStep
from nwcore.handoff.step_status import StepStatus
from nwcore.handoff.upstream_closure import upstream_closure


__all__ = [
    "Awaiting",
    "Blocked",
    "Complete",
    "Edge",
    "HandoffView",
    "NextState",
    "OrderWitness",
    "Pause",
    "PauseAnswer",
    "Ready",
    "RecordedStep",
    "SequencedStep",
    "StepStatus",
    "classify_edge",
    "upstream_closure",
]
