"""Whether a document value is absent: missing, null or an empty list."""


def absent(value) -> bool:
    return value is None or (isinstance(value, (list, tuple)) and not value)
