"""The value checks of the nwwork keys. Each states why a value is refused and how to repair it."""

from nwcore.paths.local_path import local_path
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


WIP_SIZE_LABELS = ("L", "M", "S")


def layout_check(value: object):
    if not isinstance(value, str):
        return refuse(
            "ConfigurationMalformed",
            "The lane layout is a path template, which is text.",
            "Set lanes.layout to a relative path template such as lanes/{epic}/{feature}.",
        )
    return Built(value)


def wip_limit_check(value: object):
    if not isinstance(value, dict):
        return refuse(
            "ConfigurationMalformed",
            "The WIP limits are one object with a whole number for each size, L, M and S.",
            "Set work.wip in {source} to an object with a whole number of at least 1 for each of L, M and S.",
        )
    for size, limit in value.items():
        if size not in WIP_SIZE_LABELS:
            return refuse(
                "ConfigurationMalformed",
                f"work.wip.{size} is not a size: the WIP limits are for L, M and S only.",
                f"Remove work.wip.{size} from {{source}}, or name its size L, M or S.",
            )
        if not (isinstance(limit, int) and not isinstance(limit, bool) and limit >= 1):
            return refuse(
                "ConfigurationMalformed",
                f"The WIP limit of size {size} is a whole number of at least 1.",
                f"Set work.wip.{size} in {{source}} to a whole number of at least 1, such as 4.",
            )
    return Built(value)


def store_directory_check(value: object):
    if not (isinstance(value, str) and local_path(value)):
        return refuse(
            "ConfigurationMalformed",
            "The store folder is resolved against the main checkout, so it must be a "
            "relative path inside the repository.",
            "Set work.directory to a relative path such as .nwave/work.",
        )
    return Built(value)
