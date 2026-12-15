"""Parse the text of one tier into its declared values and its defects. Pure and total: every text yields a reading.

Every refusal names the file and the key in what. Its how is the check's own how, or the default
"Supply {key} with the declared configuration shape in {source}."; a how may use {key} and {source}. The mode's
declared parent policy decides what a non-object parent does; a duplicate JSON key is refused for every mode.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from nwcore.configuration.config_key import (
    ABSENT_IF_NULL,
    IGNORE,
    IGNORE_PARENT,
    REFUSE_SECTION,
    ConfigKey,
)
from nwcore.configuration.tier_reading import TierReading
from nwcore.configuration.tiers import GLOBAL, GLOBAL_TIER, REPOSITORY_TIERS, SCOPE_TIER
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused
from nwcore.strict_json.strict_object import strict_object


if TYPE_CHECKING:
    from nwcore.configuration.configuration_mode import ConfigurationMode


ABSENT = "absent"
PRESENT = "present"
BLOCKED = "blocked"
DEFAULT_HOW = "Supply {key} with the declared configuration shape in {source}."
DEFAULT_PARENT_WHY = "The section {parent} must be an object of keys."
SECRET_OUTSIDE_WHY = "A secret setting is read from the global configuration file only; its value is never shown."
SECRET_INVALID_WHY = (
    "The secret setting does not pass its check; its value is never shown."
)


def parse_tier(
    mode: ConfigurationMode, tier: str, source: str, text: bytes | str | None
) -> TierReading:
    declared = frozenset(key.name for key in mode.keys)
    if text is None:
        return TierReading(tier=tier, source=source, declared=declared)
    document, problem = _json_object(source, text)
    if problem is not None:
        return TierReading(
            tier=tier,
            source=source,
            defects=(problem,),
            unknown=True,
            declared=declared,
        )
    values: dict[str, object] = {}
    defects: list[Defect] = []
    sections: dict[str, ConfigKey] = {}
    refused: dict[str, object] = {}
    for key in mode.keys:
        state, value, parent = _locate(document, key)
        if state == BLOCKED:
            if key.non_object_parent == IGNORE_PARENT:
                continue
            if key.non_object_parent == ABSENT_IF_NULL and value is None:
                continue
            values[key.name] = None
            if key.non_object_parent == REFUSE_SECTION:
                sections.setdefault(parent, key)
            else:
                defects.append(_blocked_key(source, key, parent))
            continue
        if state == ABSENT:
            continue
        if key.secret:
            secret_value, secret_defect = _secret(source, tier, key, value)
            if secret_defect is not None:
                defects.append(secret_defect)
                values[key.name] = None
            else:
                values[key.name] = secret_value
            continue
        if key.tiers.isdisjoint({tier}):
            if key.outside_tiers != IGNORE:
                defects.append(_outside_tier(source, key))
                values[key.name] = None
            continue
        result = key.check(value)
        if isinstance(result, Refused):
            defects.extend(
                Defect(
                    f"{defect.what}: {source}: {key.name}",
                    defect.why,
                    _how(defect.how, key.name, source),
                )
                for defect in result.defects
            )
            values[key.name] = None
            refused[key.name] = value
        elif isinstance(result, Built):
            values[key.name] = result.value
    defects.extend(
        _blocked_section(source, parent, key) for parent, key in sections.items()
    )
    defects.extend(_unknown_keys(mode, document, source))
    defects.extend(_retired_keys(mode, document, source))
    return TierReading(
        tier=tier,
        source=source,
        values=values,
        defects=tuple(defects),
        declared=declared,
        refused=refused,
    )


def _secret(
    source: str, tier: str, key: ConfigKey, value: object
) -> tuple[object, Defect | None]:
    """A secret is read from the global file only; every refusal of it is stated without its value."""
    if tier != GLOBAL:
        return None, Defect(
            _what(source, key.name), SECRET_OUTSIDE_WHY, _how("", key.name, source)
        )
    result = key.check(value)
    if isinstance(result, Refused):
        return None, Defect(
            _what(source, key.name), SECRET_INVALID_WHY, _how("", key.name, source)
        )
    return result.value, None


def _how(template: str, name: str, source: str) -> str:
    """The declared how of a refusal, with its {key} and {source} filled; the default when it declares none."""
    text = template or DEFAULT_HOW
    return text.replace("{key}", name).replace("{source}", source)


def _json_object(source: str, text: bytes | str) -> tuple[dict | None, Defect | None]:
    try:
        raw = text.decode("utf-8") if isinstance(text, bytes) else text
        data = json.loads(raw, object_pairs_hook=strict_object)
    except (ValueError, RecursionError) as error:
        return None, Defect(
            f"ConfigurationMalformed: {source}: JSON",
            str(error),
            _how("", "JSON", source),
        )
    if not isinstance(data, dict):
        return None, Defect(
            f"ConfigurationMalformed: {source}: JSON",
            "Expected an object.",
            _how("", "JSON", source),
        )
    return data, None


def _locate(document: dict, key: ConfigKey) -> tuple[str, object, str]:
    """The value at the key's path; for a section key, the section object the key's check receives whole."""
    node: object = document
    if key.section:
        for segment in key.path[:-1]:
            if not isinstance(node, dict) or segment not in node:
                return ABSENT, None, ""
            node = node[segment]
        return PRESENT, node, ""
    for index, segment in enumerate(key.path[:-1]):
        if not isinstance(node, dict) or segment not in node:
            return ABSENT, None, ""
        node = node[segment]
        if not isinstance(node, dict):
            return BLOCKED, node, ".".join(key.path[: index + 1])
    if not isinstance(node, dict) or key.path[-1] not in node:
        return ABSENT, None, ""
    return PRESENT, node[key.path[-1]], ""


def _what(source: str, name: str) -> str:
    return f"ConfigurationMalformed: {source}: {name}"


def _blocked_key(source: str, key: ConfigKey, parent: str) -> Defect:
    return Defect(
        _what(source, key.name),
        (key.parent_why or DEFAULT_PARENT_WHY).replace("{parent}", parent),
        _how("", key.name, source),
    )


def _blocked_section(source: str, parent: str, key: ConfigKey) -> Defect:
    return Defect(
        f"ConfigurationMalformed: {source}: {parent}",
        (key.parent_why or DEFAULT_PARENT_WHY).replace("{parent}", parent),
        _how("", parent, source),
    )


def _outside_tier(source: str, key: ConfigKey) -> Defect:
    if key.tiers == REPOSITORY_TIERS:
        why = "This key is repository-wide, not scoped."
    elif key.tiers == GLOBAL_TIER:
        why = "This key is read from the global configuration file only."
    elif key.tiers == SCOPE_TIER:
        why = "This key is scoped to one feature or epic, not repository-wide."
    else:
        why = "This key is not read from this file."
    return Defect(_what(source, key.name), why, _how("", key.name, source))


def _unknown_keys(mode: ConfigurationMode, document: dict, source: str) -> list[Defect]:
    defects: list[Defect] = []
    for namespace in mode.closed:
        block = document.get(namespace)
        if not isinstance(block, dict):
            continue
        accepted = mode.declared_under(namespace)
        for child in block:
            dotted = f"{namespace}.{child}"
            if mode.key(dotted) is not None:
                continue
            listed = (
                f"Remove {dotted}, or use an accepted key: {', '.join(accepted)}."
                if accepted
                else f"Remove {dotted}; the namespace {namespace} accepts no key."
            )
            defects.append(
                Defect(
                    f"UnknownKey: {source}: {dotted}",
                    f"The namespace {namespace} is closed, so an unlisted key would be silently ignored.",
                    listed,
                )
            )
    return defects


def _retired_keys(mode: ConfigurationMode, document: dict, source: str) -> list[Defect]:
    """One refusal per retired name the file still holds; the HOW names the declared key that replaces it."""
    defects: list[Defect] = []
    for old, new in mode.retired:
        if _holds_path(document, old):
            defects.append(
                Defect(
                    f"RetiredKey: {source}: {old}",
                    f"The key {old} was renamed to {new}; nothing reads the old name, so its value would be silently ignored.",
                    f"Rename {old} to {new} in {source}, then run the command again.",
                )
            )
    return defects


def _holds_path(document: dict, dotted: str) -> bool:
    node: object = document
    for segment in dotted.split("."):
        if not isinstance(node, dict) or segment not in node:
            return False
        node = node[segment]
    return True
