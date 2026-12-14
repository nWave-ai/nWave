"""Driven function ports and explicit adapter failures."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.configuration import TierReading
from nwcore.domain.documents.adr.adr_entry import AdrEntry
from nwcore.domain.documents.output_set import OutputSet
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwdes.handoff import Scope


@dataclass(frozen=True)
class Missing:
    path: str
    reason: str


@dataclass(frozen=True)
class Unreadable:
    path: str
    reason: str


@dataclass(frozen=True)
class IOFailure:
    unwritten: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class AssetMissing:
    path: str
    reason: str


@dataclass(frozen=True)
class AssetUnreadable(Refused):
    """An asset read or decode failure, reported with exit 1 by the shell."""


@dataclass(frozen=True)
class BrandUnavailable:
    failures: tuple[AssetMissing | AssetUnreadable, ...]


@dataclass(frozen=True)
class WriteResult:
    paths: tuple[tuple[str, str], ...]


ReadConfigurationTier = Callable[[str, "Scope | None"], TierReading]
ReadFile = Callable[[str], bytes | Missing | Unreadable]
WriteOutputs = Callable[[OutputSet], WriteResult | IOFailure]
ReadAsset = Callable[[str], bytes | AssetMissing | AssetUnreadable]
ReadInput = Callable[[], bytes]
ReadRegister = Callable[[str], Built[tuple[AdrEntry, ...]] | Refused | Unreadable]


@dataclass(frozen=True)
class DocumentPorts:
    configuration: ReadConfigurationTier
    file: ReadFile
    outputs: WriteOutputs
    asset: ReadAsset
    register: ReadRegister
    confinement: Callable[[tuple[str, ...]], Built[None] | Refused]
    input: ReadInput
    asset_root: str


RemovePaths = Callable[[str, tuple[str, ...]], WriteResult | IOFailure]
EnsureExclude = Callable[[str], Built[None] | IOFailure]


@dataclass(frozen=True)
class ConfigurationRead:
    values: Mapping[str, object]
    defects: tuple[Defect, ...]
    operational: bool
