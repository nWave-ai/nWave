"""The checks of the review keys: the review object whose rounds are a catalog range, and the required-or-optional words."""

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


DEFAULT_HOW = ""
REVIEW_OBJECT_KEYS = frozenset({"max_rounds", "basis", "class_decision", "slice_sizes"})
REQUIRED_OR_OPTIONAL = ("required", "optional")


def review_rounds(value: object, review: object):
    """The review object: a dict whose keys may be max_rounds, basis and class_decision.

    max_rounds is a whole number in the catalog's review range. basis is checked by review_choice; class_decision is
    the words required or optional. A review object that holds basis or class_decision and no max_rounds declares no
    rounds: the value is None and the rounds stay the default.
    """
    if not isinstance(value, dict) or set(value) - REVIEW_OBJECT_KEYS:
        return refuse(
            "ConfigurationMalformed",
            "Expected an object containing max_rounds.",
            DEFAULT_HOW,
        )
    if "class_decision" in value and value["class_decision"] not in (
        REQUIRED_OR_OPTIONAL
    ):
        return refuse(
            "ConfigurationMalformed",
            "Expected required or optional for class_decision.",
            DEFAULT_HOW,
        )
    if "max_rounds" not in value and not set(value).isdisjoint(
        {"basis", "class_decision", "slice_sizes"}
    ):
        return Built(None)
    number = value.get("max_rounds")
    if not review.accepts(number):
        return refuse(
            "ConfigurationMalformed",
            f"Expected a whole number from {review.range_text()}.",
            DEFAULT_HOW,
        )
    return Built(number)


def review_choice(value: object, _limit: object = None):
    """The basis a rejected review must give, or the class decision a new candidate needs: required or optional only."""
    if value not in REQUIRED_OR_OPTIONAL:
        return refuse(
            "ConfigurationMalformed",
            "Expected required or optional.",
            DEFAULT_HOW,
        )
    return Built(value)
