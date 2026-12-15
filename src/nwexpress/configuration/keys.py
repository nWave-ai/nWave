"""The configuration keys nwexpress declares itself, by their dotted names: the ones no other tool reads.

The common keys (examine.level, review.*, jev, lanes.trunk) are declared once in nwcore
(nwcore.domain.configuration.common_keys) and read from the one key table. The storage keys are declared by the shared
kernel (nwcore.domain.storage.keys) and are read here through it.
"""

COMMAND_BOUND = "command.bound"
REQUEST_DOMAINS = "request.domains"
STATE_STRATEGY = "state.strategy"
SKILLS_DIRECTORY = "skills.directory"
PROSE_ROOTS = "prose.roots"
# The plugins in effect for a project: the one top-level key nwexpress and nwave-ai share through the shared reader and writer.
PLUGINS = "plugins"
