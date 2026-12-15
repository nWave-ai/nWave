"""The check names a flow may name in a field's verify: each has one case in the verification module, which runs it.

A plugin's flow naming a name outside this list would check nothing, so the plugin check refuses it. is_registered and
registered_names are the one point that resolves a check name. The verification module keeps its own match; a test ties this list
to those cases, so the two cannot drift apart.
"""

REGISTERED_CHECKS = (
    "base-commit",
    "base-green",
    "chosen-green",
    "deviation-table",
    "base-tree",
    "design-without-document",
    "trunk-moved-verified",
    "architecture-tests",
    "chosen-test-files",
)


def is_registered(name: object) -> bool:
    return name in REGISTERED_CHECKS


def registered_names() -> tuple[str, ...]:
    return REGISTERED_CHECKS
