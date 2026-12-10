"""The shared flags of `prompt` and `packet`: one row per flag, its name and the meaning printed beside it.

One definition, in nwcore (ADR-CORE-003 D2.1, D2.3). The nwdes catalog binds these rows into its argument table when it
renders its module (nwdes.grammar.render_data), and nwexpress declares each flag with the meaning written here. A verb
names a shared flag by its row, never by a copy of its text; the verb law checks both tools against these rows.
"""

from __future__ import annotations

from nwcore.domain.configuration.common_keys import JEV


SHARED_FLAGS: dict[str, dict[str, str]] = {
    "kind": {
        "flag": "--kind",
        "meaning": "examine or review packet; a tool accepts only the kinds its flow declares",
    },
    "class_decision": {
        "flag": "--class-decision",
        "meaning": "the decision on the class of the finding that keeps returning, or to split the goal; a new candidate at the review round limit is refused without one of at least 30 characters, unless review.class_decision is optional, and the decision is printed; omitted below the limit and for a candidate already judged",
    },
    JEV: {
        "flag": "--jev",
        "meaning": "authorization for this invocation: authorized or unauthorized; optional, and authorized by default when neither the flag nor a configuration tier declares the key jev (repository over global, default ~/.nwave/config.json); the flag wins over configuration; the flag is never written or persisted",
    },
}
