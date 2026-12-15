"""Strict JSON decoding into frozen data: the value, or a refusal value with its fault and parts.

A repeated member name at any depth is refused, never overwritten; NaN, Infinity and -Infinity are refused; nesting
past the decoder limit is refused. The decode itself is the stdlib's; the duplicate owner is nwcore.strict_json.
"""

import json

from nwcore.record.freeze import freeze
from nwcore.record.non_json_constant import NonJsonConstant
from nwcore.record.parse_fault import ParseFault
from nwcore.record.parse_refusal import ParseRefusal
from nwcore.record.record import Record
from nwcore.result.outcome import Built
from nwcore.strict_json.duplicate_key import DuplicateKey
from nwcore.strict_json.strict_object import strict_object


def _object(pairs):
    return Record((name, freeze(child)) for name, child in strict_object(pairs).items())


def _constant(name: str):
    raise NonJsonConstant(name)


def strict_parse(data: bytes):
    try:
        text = data.decode("utf-8")
        value = json.loads(text, object_pairs_hook=_object, parse_constant=_constant)
        return Built(freeze(value))
    except RecursionError:
        return ParseRefusal(ParseFault.NESTED_TOO_DEEP)
    except DuplicateKey:
        return ParseRefusal(ParseFault.DUPLICATE_KEY)
    except NonJsonConstant as error:
        return ParseRefusal(ParseFault.NON_JSON_CONSTANT, error.name)
    except (ValueError, UnicodeError, AttributeError) as error:
        return ParseRefusal(ParseFault.MALFORMED, str(error))
