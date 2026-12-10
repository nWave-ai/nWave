"""The frozen build-time vocabulary of nwexpress's admission tables: the predicates, scopes and refusal ids its flow pack may name.

The composition root registers these names, and nwcore's reader refuses a pack row that names any other (ADR-CORE-002
OP1 = B, C1 = a). A scope names one admission point, and its rows are the precondition table the point runs. A refusal id
is the key the words of its refusal are kept under in the domain modules. The pack holds the rows; this module holds names.
"""

from __future__ import annotations

from nwcore.domain.flow.predicates.vocabulary import PREDICATES
from nwcore.domain.flow.vocabulary import Vocabulary
from nwexpress.domain.command_bound_reading import (
    COMMAND_NOT_OBJECT,
    TOP_NOT_OBJECT,
    UNREADABLE,
)
from nwexpress.domain.delivery_root import NOT_A_DELIVERY_WORKTREE, NOT_THE_INIT_CLONE
from nwexpress.domain.examine_binding import BINDING_MALFORMED, LEVEL_CHANGED


SCOPE_DELIVERY_ROOT = "delivery-root"
SCOPE_EXAMINE_BINDING = "examine-binding"
SCOPE_EXAMINE_LEVEL = "examine-level"
SCOPE_COMMAND_BOUND = "command-bound"

ADMISSION_VOCABULARY = Vocabulary(
    predicates=frozenset(PREDICATES),
    scopes=frozenset(
        {
            SCOPE_DELIVERY_ROOT,
            SCOPE_EXAMINE_BINDING,
            SCOPE_EXAMINE_LEVEL,
            SCOPE_COMMAND_BOUND,
        }
    ),
    refusals=frozenset(
        {
            NOT_A_DELIVERY_WORKTREE,
            NOT_THE_INIT_CLONE,
            BINDING_MALFORMED,
            LEVEL_CHANGED,
            TOP_NOT_OBJECT,
            UNREADABLE,
            COMMAND_NOT_OBJECT,
        }
    ),
)
