"""The fixed document destinations derived from the configuration tiers, without filesystem effects.

The tiers are read by nwcore's one reader; this module only derives the document paths from the values in effect. The
folder of a document kind is read from the location table (nwdes.configuration.locations) and never named here.
"""

from dataclasses import dataclass
from enum import Enum

from nwcore.configuration import resolve_value
from nwcore.domain.location.document_folder import UNDECLARED, document_folder
from nwcore.result.checks import checked
from nwcore.result.outcome import Built
from nwdes.configuration import keys
from nwdes.configuration.locations import LOCATIONS


HANDOFF_FILE = "handoff.json"
PRODUCT_BRIEF_FILE = "brief.md"
ARCHITECTURE_BRIEF_FILE = "architecture.md"
ACCEPTANCE_BRIEF_FILE = "acceptance.md"
# The kinds whose folder nwdes writes its own handoff and briefs in: the project (product), a feature and an epic.
MANAGED_KINDS = ("product", "feature", "epic")


class DocumentKind(str, Enum):
    Product = "Product"
    Architecture = "Architecture"
    Acceptance = "Acceptance"


@dataclass(frozen=True)
class Destinations:
    briefs: tuple[tuple[DocumentKind, str], ...]
    handoff: str
    adr_directory: str
    html_pages: bool


@dataclass(frozen=True)
class CommitLocations:
    """Private paths derived from the git port's `--git-path nwdes` answer."""

    directory: str

    @property
    def lock(self):
        return "/".join(
            (self.directory, *LOCATIONS.segments("git.private.commit_lock"))
        )

    @property
    def workspaces(self):
        return "/".join((self.directory, *LOCATIONS.segments("git.private.workspaces")))


# The readable brief is on in English unless a declared level says enabled: false.
READABLE_BRIEF_DEFAULT = {"enabled": True, "language": "en"}


def configuration_failed(tiers) -> bool:
    """Whether a tier that could set a key is unusable: the operator must repair it before a verb acts."""
    return any(tier.unknown for tier in tiers)


def document_directory(tiers, kind):
    """The folder of one document kind under the tiers in effect: its pinned key when set, else the documents root and
    the kind's folder, both read from the location table."""
    return document_folder(
        LOCATIONS, kind, lambda name: resolve_value(tiers, name, UNDECLARED)
    )


def readable_directory(tiers, scope):
    kind = scope.kind.lower()
    directory = document_directory(tiers, "product" if kind == "project" else kind)
    return (
        directory
        if kind == "project"
        else resolve_value(
            tiers,
            keys.NWDES_DIRECTORY,
            directory + "/" + scope.id if directory is not None else None,
        )
    )


def _brief_paths(directory):
    return tuple(
        (kind, directory + "/" + filename)
        for kind, filename in (
            (DocumentKind.Product, PRODUCT_BRIEF_FILE),
            (DocumentKind.Architecture, ARCHITECTURE_BRIEF_FILE),
            (DocumentKind.Acceptance, ACCEPTANCE_BRIEF_FILE),
        )
    )


def readable_paths(tiers, scope):
    directory = readable_directory(tiers, scope) if scope is not None else None
    if directory is None:
        return ()
    briefs = _brief_paths(directory)
    return (
        directory + "/" + HANDOFF_FILE,
        *(path for _, path in briefs),
        *(path[:-3] + ".html" for _, path in briefs),
    )


def pages_enabled(tiers):
    """Whether feature and project HTML pages are generated: unless documents.html is false."""
    return resolve_value(tiers, keys.DOCUMENTS_HTML, True) is not False


def resolve(tiers, scope):
    """Derive every fixed filename from the values in effect, or refuse with every defect of the tiers."""
    problems = tuple(defect for tier in tiers for defect in tier.defects)
    if problems:
        return checked(None, problems)
    directory = readable_directory(tiers, scope)
    briefs = _brief_paths(directory)
    return Built(
        Destinations(
            briefs,
            directory + "/" + HANDOFF_FILE,
            document_directory(tiers, "adr"),
            pages_enabled(tiers),
        )
    )
