"""How a probed command starts: an interpreter runs a module entry, or the declared file itself."""

from enum import Enum


class Launch(Enum):
    """How a probed command starts: an interpreter runs a module entry, or the declared file itself."""

    INTERPRETER = "interpreter"
    DECLARED_EXECUTABLE = "declared-executable"
