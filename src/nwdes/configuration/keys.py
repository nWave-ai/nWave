"""The configuration keys nwdes reads, by their dotted names. The one place nwdes names a key of its own.

The common keys are declared once in nwcore (nwcore.domain.configuration.common_keys). They are re-exported here so the
nwdes readers name every key they read from this module; no nwdes module declares a common name. The folder keys of the
document kinds are common too: their rows are in the location table, so they are declared with it.
"""

from nwcore.domain.configuration.common_keys import (
    ADR_DIRECTORY,
    DOCUMENTS_HTML,
    DOCUMENTS_PROTECTED,
    DOCUMENTS_PROTECTED_DEFAULT,
    DOCUMENTS_READABLE_BRIEF,
    DOCUMENTS_ROOT,
    EPIC_DIRECTORY,
    EXAMINE_LEVEL,
    EXAMINE_PUBLIC,
    FEATURE_DIRECTORY,
    JEV,
    LANES_DISPOSABLE,
    LANES_OPEN_LIMIT,
    LANES_ROOT,
    LANES_TRUNK,
    MODEL_RUNTIME,
    PROJECT_DIRECTORY,
    REVIEW_BASIS,
    REVIEW_CLASS_DECISION,
    REVIEW_MAX_ROUNDS,
)


NWDES_DIRECTORY = "nwdes.directory"

__all__ = [
    "ADR_DIRECTORY",
    "DOCUMENTS_HTML",
    "DOCUMENTS_PROTECTED",
    "DOCUMENTS_PROTECTED_DEFAULT",
    "DOCUMENTS_READABLE_BRIEF",
    "DOCUMENTS_ROOT",
    "EPIC_DIRECTORY",
    "EXAMINE_LEVEL",
    "EXAMINE_PUBLIC",
    "FEATURE_DIRECTORY",
    "JEV",
    "LANES_DISPOSABLE",
    "LANES_OPEN_LIMIT",
    "LANES_ROOT",
    "LANES_TRUNK",
    "MODEL_RUNTIME",
    "NWDES_DIRECTORY",
    "PROJECT_DIRECTORY",
    "REVIEW_BASIS",
    "REVIEW_CLASS_DECISION",
    "REVIEW_MAX_ROUNDS",
]
