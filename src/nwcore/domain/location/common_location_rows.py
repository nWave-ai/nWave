"""The common location rows: the folders every tool reads, with no tool word in any name (ADR-CORE-003 A2, A5 P15, P10).

git.common is the git common directory of a checkout; git.checkout is its parent, the main checkout that holds the
repository configuration. home is the operating system's home folder for the global configuration. cache is the folder
the global configuration names with cache.directory (a key row); its default is the home folder's .cache/nwave, and the
lane temporary folders and the legacy folders are children of it.

documents is the documents root, a key row of documents.root. Each document kind is one row below it, written out in
full: a child row whose segment is the kind's folder under the root, with its resolution (the order its folder is tried
in) as data. A kind whose documents sit at the root itself is a key row with the root-itself resolution. product, feature,
epic and adr pin their full-path keys; adr sits under the product folder, so its segments come through the product row.
The kinds that sit in one folder of the root may name a container folder under the root with documents.<kind>.container;
feature, epic and adr take their folder from their scope and their own key, so they name no container.
"""

from nwcore.domain.configuration.common_keys import (
    ADR_DIRECTORY,
    CACHE_DIRECTORY,
    DOCUMENTS_ROOT,
    EPIC_DIRECTORY,
    FEATURE_DIRECTORY,
    PROJECT_DIRECTORY,
)
from nwcore.domain.location.location_kind import LocationKind
from nwcore.domain.location.location_row import (
    CONTAINER,
    PINNED,
    ROOT,
    ROOT_ITSELF,
    LocationRow,
)


def kind_folder_key(kind: str) -> str:
    """The configuration key that overrides the folder of one document kind: one declared key per kind row."""
    return f"documents.{kind}.directory"


COMMON_LOCATION_ROWS = (
    LocationRow("git.common", LocationKind.GIT_DERIVED),
    LocationRow("git.checkout", LocationKind.GIT_DERIVED),
    LocationRow("configuration", LocationKind.CHILD, ".nwave", parent="git.checkout"),
    LocationRow(
        "configuration.file", LocationKind.CHILD, "config.json", parent="configuration"
    ),
    LocationRow(
        "configuration.plugins_lock",
        LocationKind.CHILD,
        "plugins.lock.json",
        parent="configuration",
    ),
    LocationRow(
        "configuration.examine",
        LocationKind.CHILD,
        "examine.json",
        parent="configuration",
    ),
    LocationRow(
        "configuration.prereview",
        LocationKind.CHILD,
        "prereview.json",
        parent="configuration",
    ),
    LocationRow("home", LocationKind.SYSTEM),
    LocationRow("home.configuration", LocationKind.CHILD, ".nwave", parent="home"),
    LocationRow(
        "home.configuration.file",
        LocationKind.CHILD,
        "config.json",
        parent="home.configuration",
    ),
    LocationRow("home.cache", LocationKind.CHILD, ".cache", parent="home"),
    LocationRow("home.cache.nwave", LocationKind.CHILD, "nwave", parent="home.cache"),
    LocationRow("cache", LocationKind.KEY, CACHE_DIRECTORY),
    LocationRow(
        "cache.lane_folders", LocationKind.CHILD, "lane-folders", parent="cache"
    ),
    LocationRow("cache.legacy", LocationKind.CHILD, "tmp-proof", parent="cache"),
    LocationRow(
        "cache.frozen_candidates",
        LocationKind.CHILD,
        "frozen-candidates",
        parent="cache",
    ),
    LocationRow(
        "lane.environments",
        LocationKind.CHILD,
        "lane-environments",
        parent="git.common",
    ),
    LocationRow("documents", LocationKind.KEY, DOCUMENTS_ROOT),
    LocationRow(
        "document.product",
        LocationKind.CHILD,
        "product",
        parent="documents",
        pinned_key=PROJECT_DIRECTORY,
        resolution=(PINNED, ROOT),
    ),
    LocationRow(
        "document.feature",
        LocationKind.CHILD,
        "feature",
        parent="documents",
        pinned_key=FEATURE_DIRECTORY,
        resolution=(PINNED, ROOT),
    ),
    LocationRow(
        "document.epic",
        LocationKind.CHILD,
        "epic",
        parent="documents",
        pinned_key=EPIC_DIRECTORY,
        resolution=(PINNED, ROOT),
    ),
    LocationRow(
        "document.research",
        LocationKind.CHILD,
        "research",
        parent="documents",
        pinned_key=kind_folder_key("research"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.analysis",
        LocationKind.CHILD,
        "analysis",
        parent="documents",
        pinned_key=kind_folder_key("analysis"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.mikado",
        LocationKind.CHILD,
        "mikado",
        parent="documents",
        pinned_key=kind_folder_key("mikado"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.architecture",
        LocationKind.CHILD,
        "architecture",
        parent="documents",
        pinned_key=kind_folder_key("architecture"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.adoption",
        LocationKind.CHILD,
        "adoption",
        parent="documents",
        pinned_key=kind_folder_key("adoption"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.deals",
        LocationKind.CHILD,
        "deals",
        parent="documents",
        pinned_key=kind_folder_key("deals"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.refactoring",
        LocationKind.CHILD,
        "refactoring",
        parent="documents",
        pinned_key=kind_folder_key("refactoring"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.discuss",
        LocationKind.CHILD,
        "discuss",
        parent="documents",
        pinned_key=kind_folder_key("discuss"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.develop",
        LocationKind.CHILD,
        "develop",
        parent="documents",
        pinned_key=kind_folder_key("develop"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.code",
        LocationKind.CHILD,
        "code",
        parent="documents",
        pinned_key=kind_folder_key("code"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.archive",
        LocationKind.CHILD,
        "archive",
        parent="documents",
        pinned_key=kind_folder_key("archive"),
        resolution=(PINNED, CONTAINER, ROOT),
    ),
    LocationRow(
        "document.project-brief",
        LocationKind.KEY,
        DOCUMENTS_ROOT,
        pinned_key=kind_folder_key("project-brief"),
        resolution=(PINNED, ROOT_ITSELF),
    ),
    LocationRow(
        "document.market-context",
        LocationKind.KEY,
        DOCUMENTS_ROOT,
        pinned_key=kind_folder_key("market-context"),
        resolution=(PINNED, ROOT_ITSELF),
    ),
    LocationRow(
        "document.stakeholders",
        LocationKind.KEY,
        DOCUMENTS_ROOT,
        pinned_key=kind_folder_key("stakeholders"),
        resolution=(PINNED, ROOT_ITSELF),
    ),
    LocationRow(
        "document.adr",
        LocationKind.CHILD,
        "architecture",
        parent="document.product",
        pinned_key=ADR_DIRECTORY,
        resolution=(PINNED, ROOT),
    ),
)
