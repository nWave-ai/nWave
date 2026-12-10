"""The refusal of a sequence in which two or more checks declare the same order. It names the order and every id that
shares it. The combinator returns it at run time, before any check runs; it is not raised at construction."""

from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused
from nwcore.result.refusal import Refusal


def order_tie_refusal(order: int, ids: tuple[str, ...]) -> Refused:
    names = ", ".join(ids)
    return Refused(
        Refusal(
            Defect(
                what=f"checks share order {order}",
                why=f"checks {names} all declare order {order}, so their run order is undefined",
                how=f"give each of {names} a distinct integer order",
            )
        )
    )
