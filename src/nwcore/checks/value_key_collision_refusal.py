"""The refusal of a value key that a second check returns: it names the key and both ids. The combinator returns it at the
merge that finds the repeat, so the second check has already run and no later check runs."""

from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused
from nwcore.result.refusal import Refusal


def value_key_collision_refusal(key: str, first_id: str, second_id: str) -> Refused:
    return Refused(
        Refusal(
            Defect(
                what=f"value key {key!r} returned twice",
                why=f"checks {first_id} and {second_id} both return it, and the record holds one value per key",
                how=f"rename the key in one of {first_id} or {second_id} so that each key has one producer",
            )
        )
    )
