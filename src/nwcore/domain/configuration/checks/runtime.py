"""The checks of the model runtime and of the Jev consent: the role table of the runtime and the authorized word."""

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


DEFAULT_HOW = ""
JEV_NAMES = ("authorized", "unauthorized")


def model_runtime(value: object, _limit: object = None):
    if not isinstance(value, dict):
        return refuse(
            "ConfigurationMalformed",
            "Expected an object with default and roles.",
            DEFAULT_HOW,
        )
    unknown = set(value) - {"default", "roles"}
    if unknown:
        return refuse(
            "ConfigurationMalformed",
            f"Unsupported keys {sorted(unknown)!r}.",
            DEFAULT_HOW,
        )
    roles = value.get("roles")
    if roles is None:
        return Built(value)
    if not isinstance(roles, dict):
        return refuse("ConfigurationMalformed", "Expected an object.", DEFAULT_HOW)
    for pair in roles.values():
        if (
            not isinstance(pair, dict)
            or set(pair) != {"provider", "model"}
            or not isinstance(pair.get("provider"), str)
            or not isinstance(pair.get("model"), str)
        ):
            return refuse(
                "ConfigurationMalformed",
                "Expected exactly provider and model as strings.",
                DEFAULT_HOW,
            )
    return Built(value)


def jev_consent(value: object, _limit: object = None):
    if value not in JEV_NAMES:
        return refuse(
            "ConfigurationMalformed",
            "Expected 'authorized' or 'unauthorized'.",
            DEFAULT_HOW,
        )
    return Built(value)
