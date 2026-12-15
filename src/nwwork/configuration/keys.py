"""The configuration keys of nwwork and their defaults: the keys nwwork owns.

The trunk is a common key with no default (nwcore's table, ADR-CORE-003 owner decision 3). No other module of nwwork
names a key or holds a default of the configuration (ADR-WORK-001 4.3).
"""

LANES_LAYOUT = "lanes.layout"
WORK_DIRECTORY = "work.directory"
# One section of the work namespace: the WIP limit of each size (L, M, S), each a whole number of at least 1.
WIP_LIMITS = "work.wip"

STORE_DIRECTORY_DEFAULT = ".nwave/work"

# The most cards of each size that may be in doing; four for each size when the project sets none.
WIP_LIMIT_DEFAULT = {"L": 4, "M": 4, "S": 4}
