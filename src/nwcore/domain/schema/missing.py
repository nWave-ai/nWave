"""The predicate that decides whether an absent required member is a MissingFact."""

from nwcore.domain.schema.required_error import RequiredError


def missing_kind(parent, child):
    """Whether an absent required member is a MissingFact: a list reports by its own error, any other member by its record's."""
    error = child.required_error if child.kind == "array" else parent.required_error
    return error is RequiredError.MissingFact
