from enum import Enum


class Holds(Enum):
    """Whether a counted lane holds commits the trunk does not. A detached worktree has no branch to ask, so its answer is
    not determined."""

    YES = "yes"
    NO = "no"
    UNDETERMINED = "not determined"
