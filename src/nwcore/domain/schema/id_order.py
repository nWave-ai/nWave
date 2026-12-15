"""The sort key of an identity: its kind letters, then its number."""

import re


def id_order(identity):
    return (
        identity.rstrip("0123456789"),
        int(re.search(r"\d+$", identity)[0]),
    )
