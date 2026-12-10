"""The sentence a lever refusal gives: the key, the word optional, and the two files where the key can be declared.

Every lever (review.basis, review.class_decision, request.domains) is required when nothing is declared. The word
`optional` is the explicit opt-out. The repository file wins over the global file, as the tier precedence reads them.
"""

from __future__ import annotations


def opt_out_sentence(key: str) -> str:
    return (
        f'To allow it, set "{key}": "optional" in <repo>/.nwave/config.json '
        "(the repository file wins) or in ~/.nwave/config.json (the global file); "
        "the default is required"
    )
