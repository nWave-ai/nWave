"""The parts of the fix a defect names: where in the workflow file, which key, and the value it must have.

nwcore returns these parts and no words. The command that reports the refusal renders them into its HOW line.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Remedy:
    where: str
    key: str
    expected: str
