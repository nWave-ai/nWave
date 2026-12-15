"""The work record configuration after every key has its value or its default."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Configuration:
    trunk: str
    layout: str
    store_directory: str
    open_limit: int
