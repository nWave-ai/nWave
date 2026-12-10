"""The text of a value that may not be text: exact str is kept, any other object becomes one fixed placeholder word.

A refusal or a line is built from a value a caller may pass. The representation of such a value can run user code,
raise, or be arbitrarily large, so no text operation touches a value before its exact type is known to be str.
"""

from __future__ import annotations


class PlainText:
    """The text a value shows: the value itself when its type is exactly str, otherwise the placeholder word."""

    PLACEHOLDER = "(not text)"

    @staticmethod
    def of(value: object) -> str:
        if type(value) is str:
            return value
        return PlainText.PLACEHOLDER

    @staticmethod
    def quoted(value: object) -> str:
        """The representation of an exact str; the placeholder for any other value, whose representation is never read."""
        if type(value) is str:
            return repr(value)
        return PlainText.PLACEHOLDER
