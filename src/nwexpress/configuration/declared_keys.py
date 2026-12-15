"""The configuration keys nwexpress reads from its tiers, as rows of nwcore's declared-key reader.

A row names the mode view it reads, the key it returns and the words of the file it refuses. The keys and the words of
the file are data: the keys come from the mode and the words from the generated vocabulary (wording/declared_keys.toml).
The reading is nwcore's (nwcore.configuration.declared_key); this module decides no value. The closed words of the two
choice keys are declared here, next to their keys.
"""

from __future__ import annotations

from nwcore.configuration.closed_choice import ClosedChoice
from nwcore.configuration.declared_key import DeclaredKey
from nwcore.configuration.shape_words import ShapeWords
from nwcore.configuration.tier_key import TierKey
from nwcore.domain.configuration.common_keys import (
    EXAMINE_LEVEL,
    EXAMINE_SIZES,
    JEV,
    REVIEW_CLASS_DECISION,
    REVIEW_MAX_ROUNDS,
    REVIEW_SLICE_SIZES,
)
from nwexpress.configuration.keys import (
    COMMAND_BOUND,
    PROSE_ROOTS,
    REQUEST_DOMAINS,
    SKILLS_DIRECTORY,
    STATE_STRATEGY,
)
from nwexpress.configuration.mode import NWEXPRESS_TABLE
from nwexpress.configuration.wording_declared_keys import DOCUMENT


CLOSED_WORDS = ("required", "optional")


def _words(section: str) -> ShapeWords:
    return ShapeWords(**DOCUMENT[section])


CONSENT_KEY = DeclaredKey(TierKey(NWEXPRESS_TABLE, JEV), _words("consent"))
STATE_STRATEGY_KEY = DeclaredKey(
    TierKey(NWEXPRESS_TABLE, STATE_STRATEGY), _words("state_strategy")
)
REVIEW_ROUNDS_KEY = DeclaredKey(
    TierKey(
        NWEXPRESS_TABLE,
        REVIEW_MAX_ROUNDS,
        reads=(REVIEW_MAX_ROUNDS, REVIEW_CLASS_DECISION),
    ),
    _words("review_rounds"),
)
EXAMINE_LEVEL_KEY = DeclaredKey(
    TierKey(NWEXPRESS_TABLE, EXAMINE_LEVEL), _words("examine_level")
)
EXAMINE_SIZES_KEY = DeclaredKey(
    TierKey(NWEXPRESS_TABLE, EXAMINE_SIZES), _words("examine_level")
)
REVIEW_SLICE_SIZES_KEY = DeclaredKey(
    TierKey(NWEXPRESS_TABLE, REVIEW_SLICE_SIZES), _words("review_rounds")
)
PROSE_ROOTS_KEY = DeclaredKey(
    TierKey(NWEXPRESS_TABLE, PROSE_ROOTS), _words("prose_roots")
)
SKILLS_DIRECTORY_KEY = DeclaredKey(
    TierKey(NWEXPRESS_TABLE, SKILLS_DIRECTORY), _words("skills_directory")
)
COMMAND_BOUND_KEY = TierKey(NWEXPRESS_TABLE, COMMAND_BOUND)

CLASS_DECISION_CHOICE = ClosedChoice(
    mode=NWEXPRESS_TABLE.view((REVIEW_MAX_ROUNDS, REVIEW_CLASS_DECISION)),
    key=REVIEW_CLASS_DECISION,
    words=CLOSED_WORDS,
    meaning=DOCUMENT["review_class_decision"]["meaning"],
)
REQUEST_DOMAINS_CHOICE = ClosedChoice(
    mode=NWEXPRESS_TABLE.view((REQUEST_DOMAINS,)),
    key=REQUEST_DOMAINS,
    words=CLOSED_WORDS,
    meaning=DOCUMENT["request_domains"]["meaning"],
)
