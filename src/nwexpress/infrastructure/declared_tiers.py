"""The declared configuration keys nwexpress reads from its tiers, and the translation of a catalog or cache-folder defect.

Each key is a row of nwexpress.configuration.declared_keys, read by nwcore's declared-key reader (nwcore.configuration.
declared_key), which owns the shape checks and the tier loop; a row holds the key, its view and the words of its refusal
(generated from wording/declared_keys.toml). The functions here name the reading each caller needs: the value a tier
declares, or None when it declares none. The catalog and cache-folder functions re-raise a defect of their own reader with
that defect's words; they read no key of a tier.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.configuration import ConfigurationLocations
from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwcore.domain.sizes.size_rules import SizeRules
from nwexpress.domain.configuration_refusal import configuration_refusal
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId


if TYPE_CHECKING:
    from pathlib import Path

    from nwcore.domain.rigor.review_limit import ReviewLimit


def consent_declared(project_root: Path, home: Path, tier: str) -> tuple[object, ...]:
    """(value,) when the tier declares jev, () otherwise. A consent file that cannot be used is refused."""
    from nwexpress.configuration.declared_keys import CONSENT_KEY

    name = CONSENT_KEY.key.name
    values = CONSENT_KEY.reading(tier, project_root, home, configuration_refusal).values
    return (values[name],) if name in values else ()


def state_strategy_declared(project_root: Path, home: Path, tier: str) -> str | None:
    """The strategy the tier declares, or None when it declares none. A value outside the closed list is refused."""
    from nwexpress.configuration.declared_keys import STATE_STRATEGY_KEY

    return STATE_STRATEGY_KEY.value(tier, project_root, home, configuration_refusal)


def review_rounds_declared(
    project_root: Path, home: Path, tier: str = REPOSITORY
) -> int | None:
    """The rounds the tier declares, or None when it declares none. A value outside the catalog range is refused by the table."""
    from nwexpress.configuration.declared_keys import REVIEW_ROUNDS_KEY

    return REVIEW_ROUNDS_KEY.value(tier, project_root, home, configuration_refusal)


def examine_level_declared(
    project_root: Path, home: Path, tier: str = REPOSITORY
) -> str | None:
    """The level the tier declares, or None when it declares none. A level the catalog does not name is refused by the table."""
    from nwexpress.configuration.declared_keys import EXAMINE_LEVEL_KEY

    return EXAMINE_LEVEL_KEY.value(tier, project_root, home, configuration_refusal)


def prose_roots_declared(project_root: Path, home: Path) -> tuple[str, ...]:
    """The path patterns the repository declares as prose roots, or () when it declares none. Only the repository tier is read:
    what a review trusts as form is the project's decision, never an account's. A value the key table refuses is refused."""
    from nwexpress.configuration.declared_keys import PROSE_ROOTS_KEY

    declared = PROSE_ROOTS_KEY.value(
        REPOSITORY, project_root, home, configuration_refusal
    )
    return tuple(str(root) for root in declared) if isinstance(declared, tuple) else ()


def size_rules_declared(project_root: Path, home: Path) -> SizeRules:
    """The size rule the repository declares for project_root; see size_rules_declared_at."""
    return size_rules_declared_at(ConfigurationLocations.of(project_root, home=home))


def size_rules_declared_at(locations: ConfigurationLocations) -> SizeRules:
    """The size rule the repository declares at locations the caller already resolved, so a command resolves the project
    root once for both keys: the examine sizes and the per-slice review sizes, each the built-in list when the project
    declares none. A list the key table refuses is refused with the table's WHAT, WHY and HOW."""
    from nwcore.domain.configuration.common_keys import (
        EXAMINE_SIZES_DEFAULT,
        REVIEW_SLICE_SIZES_DEFAULT,
    )
    from nwexpress.configuration.declared_keys import (
        EXAMINE_SIZES_KEY,
        REVIEW_SLICE_SIZES_KEY,
    )

    examine = EXAMINE_SIZES_KEY.value_at(REPOSITORY, locations, configuration_refusal)
    slices = REVIEW_SLICE_SIZES_KEY.value_at(
        REPOSITORY, locations, configuration_refusal
    )
    return SizeRules.of(
        EXAMINE_SIZES_DEFAULT if examine is None else examine,
        REVIEW_SLICE_SIZES_DEFAULT if slices is None else slices,
    )


def review_class_decision_required(project_root: Path, home: Path) -> bool:
    """True unless the configuration declares the class decision optional at the review limit.

    The repository tier decides when it declares one; otherwise the global tier does.
    """
    from nwcore.configuration import effective_word
    from nwexpress.configuration.declared_keys import CLASS_DECISION_CHOICE

    return (
        effective_word(CLASS_DECISION_CHOICE, project_root, home, configuration_refusal)
        != "optional"
    )


def request_domains_required(project_root: Path, home: Path) -> bool:
    """True unless the configuration declares the request domains optional."""
    from nwcore.configuration import effective_word
    from nwexpress.configuration.declared_keys import REQUEST_DOMAINS_CHOICE

    return (
        effective_word(
            REQUEST_DOMAINS_CHOICE, project_root, home, configuration_refusal
        )
        != "optional"
    )


def catalog_review() -> ReviewLimit:
    """The review limit the catalog holds; a missing or damaged catalog is refused with the catalog's WHAT, WHY and HOW."""
    from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
    from nwcore.result.outcome import Refused

    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        defect = loaded.defects[0]
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=defect.what,
            why=defect.why,
            how=defect.how,
        )
    return loaded.value.review


def catalog_examine():
    """The examine limit the catalog holds; a missing or damaged catalog is refused with the catalog's WHAT, WHY and HOW."""
    from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
    from nwcore.result.outcome import Refused

    loaded = LimitsCatalog.read()
    if isinstance(loaded, Refused):
        defect = loaded.defects[0]
        raise Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=defect.what,
            why=defect.why,
            how=defect.how,
        )
    return loaded.value.examine


def cache_folder_declared(project_root: Path, home: Path) -> Path:
    """The cache folder in effect for a run in project_root, from the one resolver of nwcore (ADR-CORE-003 D1.5, P10). A
    refusal of the configuration files is raised with the reader's own WHAT, WHY and HOW."""
    return cache_folder_declared_at(
        ConfigurationLocations.of(project_root, home=home), home
    )


def cache_folder_declared_at(locations: ConfigurationLocations, home: Path) -> Path:
    """The cache folder in effect for locations already built; a refusal of the configuration files is raised with the reader's own WHAT, WHY and HOW."""
    from nwcore.adapters.configuration.cache_folder_of import cache_folder_at
    from nwcore.result.outcome import Refused

    resolved = cache_folder_at(locations, home)
    if isinstance(resolved, Refused):
        first = resolved.defects[0]
        raise configuration_refusal(first.what, first.why, first.how)
    return resolved.value


def skills_directory_declared(home: Path) -> str | None:
    """The skills folder the global configuration names, or None when it names none. It is a machine fact, so the reader
    reads the home folder's file only: no repository file is read for it (ADR-CORE-003 A2 row 19, D1.5)."""
    from nwexpress.configuration.declared_keys import SKILLS_DIRECTORY_KEY

    return SKILLS_DIRECTORY_KEY.value(GLOBAL, home, home, configuration_refusal)
