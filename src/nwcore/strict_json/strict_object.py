from nwcore.strict_json.duplicate_key import DuplicateKey


def strict_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise DuplicateKey("Duplicate JSON key")
    return value
