"""A refused decode: the fault and its parts. It carries no sentence; the caller words it."""

from dataclasses import dataclass

from nwcore.record.parse_fault import ParseFault


@dataclass(frozen=True)
class ParseRefusal:
    fault: ParseFault
    detail: str = ""
