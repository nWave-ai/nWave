"""The configuration keys a role verb's view reads, by the kind and the verb of the role (ADR-CORE-003 D1.7).

A fixed verb declares its keys in its grammar row (grammar.toml, `reads`). A role verb has no row of its own, so its keys
are declared here. Every role verb resolves the document destinations: the four nwdes directories (its scope may be a
feature, an epic or the project), the ADR register and the HTML switch. On top of that, the verbs listed below resolve more:
a close that renders a readable brief reads documents.readable_brief; an examination close and an expectations close (and
the waiver that closes an examination) read examine.level; a review close reads its basis and its round limit.

review.max_rounds is a section key: its check receives the whole review object, so a view that reads it also reads
review.class_decision, the companion the section check validates with it.

Every entry is confirmed by a traced run of the acceptance suite (every call's asked keys, each one in the view).
"""

from nwcore.domain.configuration.common_keys import (
    DOCUMENTS_READABLE_BRIEF,
    EXAMINE_LEVEL,
    REVIEW_BASIS,
    REVIEW_CLASS_DECISION,
    REVIEW_MAX_ROUNDS,
)
from nwcore.domain.location.common_location_rows import COMMON_LOCATION_ROWS
from nwcore.domain.location.document_folder import (
    document_container_keys,
    document_folder_keys,
)
from nwdes.configuration import keys


DESTINATION_READS = (
    keys.DOCUMENTS_ROOT,
    keys.DOCUMENTS_PROTECTED,
    keys.NWDES_DIRECTORY,
    keys.FEATURE_DIRECTORY,
    keys.EPIC_DIRECTORY,
    keys.PROJECT_DIRECTORY,
    keys.ADR_DIRECTORY,
    keys.DOCUMENTS_HTML,
)

_BRIEF_CLOSES = frozenset(
    {
        ("product", "close"),
        ("design", "close"),
        ("acceptance", "close"),
        ("charter", "close"),
        ("examine", "close"),
        ("expectations", "close"),
    }
)
_EXAMINE_LEVEL_VERBS = frozenset(
    {("examine", "close"), ("expectations", "close"), ("expectations", "waiver add")}
)
_REVIEW_LIMIT_VERBS = frozenset({("review", "close")})

# Keys a fixed row validates though its code path never resolves them: the prompt bundle refuses a damaged shared review
# basis (acceptance test_bundle_review_scope). They are declared here, not in grammar.toml, because the one-declaration law
# of review.basis counts the generated grammar module as a declaration of the key.
VALIDATED_BY_FIXED_ROW = {("prompt", None): (REVIEW_BASIS,)}

# The per-kind folder and container keys the document verbs resolve: one key per kind row, derived from the rows, so the
# verbs read every kind's override without a second list of kinds.
DOCUMENT_FOLDER_KEYS = (
    *document_folder_keys(COMMON_LOCATION_ROWS),
    *document_container_keys(COMMON_LOCATION_ROWS),
)
RESOLVED_BY_FIXED_ROW = {
    ("document", "write"): DOCUMENT_FOLDER_KEYS,
    ("document", "read"): DOCUMENT_FOLDER_KEYS,
    ("document", "locate"): DOCUMENT_FOLDER_KEYS,
}


def role_reads(kind: str, name: str) -> tuple[str, ...]:
    """The keys the view of the role verb `name` of `kind` reads."""
    reads = list(DESTINATION_READS)
    if (kind, name) in _BRIEF_CLOSES:
        reads.append(DOCUMENTS_READABLE_BRIEF)
    if (kind, name) in _EXAMINE_LEVEL_VERBS:
        reads.append(EXAMINE_LEVEL)
    if (kind, name) in _REVIEW_LIMIT_VERBS:
        reads += [REVIEW_BASIS, REVIEW_MAX_ROUNDS]
    if REVIEW_MAX_ROUNDS in reads:
        reads.append(REVIEW_CLASS_DECISION)
    return tuple(reads)
