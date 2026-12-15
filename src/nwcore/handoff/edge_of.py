"""The state of a dependency edge from the witness its dependant kept and the count of its upstream step's records."""

from nwcore.handoff.edge import Edge
from nwcore.handoff.order_witness import OrderWitness


def classify_edge(witness: OrderWitness | None, upstream_count: int) -> Edge:
    """Unwitnessed when no witness was kept, since a missing witness is never a count of zero. Stale when the upstream
    has more records than the witness counted; fresh otherwise."""
    if witness is None:
        return Edge.UNWITNESSED
    if witness.revision < upstream_count:
        return Edge.STALE
    return Edge.FRESH
