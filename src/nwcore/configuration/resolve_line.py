"""A line resolved over tiers: the first value declared, from the flag, the repository, the global file, then the default."""


def resolve_line(flag, repository, global_, default):
    for value in (flag, repository, global_):
        if value is not None:
            return value
    return default
