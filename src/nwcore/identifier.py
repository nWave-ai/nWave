"""The identifier grammar of work items: lowercase letters, digits and hyphens.

One owner for every package that names a feature or an epic (the work record, the lane branch and
the lane folder are all built from the identifier). nwdes keeps its own copy until a later slice
switches it to this module.
"""

import re


IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]*")


def is_identifier(text: object) -> bool:
    return isinstance(text, str) and IDENTIFIER.fullmatch(text) is not None
