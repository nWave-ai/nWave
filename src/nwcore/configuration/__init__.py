"""The configuration mechanism of the engine: declared keys, one tier reader, one precedence.

A mode declares its keys as data in its own package; nwcore holds no key of any mode. The reader reads the three
tiers from the locations it is given and never the environment.

The names below load on first use. Importing one submodule, for example the tier names in nwcore.configuration.tiers,
does not load the reader and the declarations with it: each importer pays for the modules it names.
"""

from importlib import import_module


__all__ = [
    "ClosedChoice",
    "ConfigKey",
    "Configuration",
    "ConfigurationLocations",
    "ConfigurationMode",
    "ConfigurationScope",
    "TierReading",
    "effective_word",
    "parse_tier",
    "read_configuration",
    "read_configuration_at",
    "read_tier",
    "read_tiers",
    "resolve",
    "resolve_value",
]

_HOME = {
    "ClosedChoice": "closed_choice",
    "ConfigKey": "config_key",
    "Configuration": "configuration",
    "ConfigurationLocations": "configuration_locations",
    "ConfigurationMode": "configuration_mode",
    "ConfigurationScope": "configuration_scope",
    "TierReading": "tier_reading",
    "effective_word": "closed_word",
    "parse_tier": "tier_parse",
    "read_configuration": "tier_files",
    "read_configuration_at": "tier_files",
    "read_tier": "tier_files",
    "read_tiers": "tier_files",
    "resolve": "precedence",
    "resolve_value": "precedence",
}


def __getattr__(name: str):
    module = _HOME.get(name)
    if module is None:
        raise AttributeError(f"module 'nwcore.configuration' has no attribute {name!r}")
    value = getattr(import_module(f"nwcore.configuration.{module}"), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted({*globals(), *__all__})
