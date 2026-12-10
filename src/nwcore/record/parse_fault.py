"""The ways strict decoding refuses bytes; the owner of the words is the caller that renders a refusal."""

from enum import Enum


class ParseFault(Enum):
    DUPLICATE_KEY = "duplicate_key"
    NON_JSON_CONSTANT = "non_json_constant"
    NESTED_TOO_DEEP = "nested_too_deep"
    MALFORMED = "malformed"
