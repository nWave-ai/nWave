"""The check of the examine level: one of the level names the catalog holds."""

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


def examine_level(value: object, examine: object):
    if not isinstance(value, str) or examine.named(value) is None:
        return refuse(
            "ConfigurationMalformed",
            f"{value!r} is not an examine level. Expected {examine.or_text()}.",
            f"run `nwave-ai rigor --examine-level {examine.default}` or correct {{key}} in {{source}}",
        )
    return Built(value)
