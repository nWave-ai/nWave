"""Where the nwexpress checkout keeps its source and templates, found from this module and never from the working directory."""

from __future__ import annotations

from pathlib import Path

from nwexpress.configuration.locations import LOCATIONS
from nwexpress.domain.length_floors import LengthFloors


class PackagePaths:
    _THIS_FILE = Path(__file__).resolve()
    SOURCE = _THIS_FILE.parents[2]
    CHECKOUT = _THIS_FILE.parents[1]
    REPOSITORY = _THIS_FILE.parents[3]
    TEMPLATES = CHECKOUT.joinpath(*LOCATIONS.segments("package.templates"))
    SCHEMAS = CHECKOUT.joinpath(*LOCATIONS.segments("package.schemas"))
    ADMISSION_PACK = CHECKOUT.joinpath(*LOCATIONS.segments("package.admission"))
    MANIFEST = CHECKOUT.joinpath(*LOCATIONS.segments("package.manifest"))
    REQUEST_TEMPLATE = CHECKOUT.joinpath(
        *LOCATIONS.segments("package.request_template")
    )

    @classmethod
    def jev_skill(cls) -> Path:
        """The Jev skill of the nWave checkout that ships this nwexpress, found from this module."""
        return cls.CHECKOUT.parents[1] / "nWave" / "skills" / "nw-typesafe-system-one"

    @classmethod
    def shipped_schemas(cls) -> list[str]:
        return sorted(item.name for item in cls.SCHEMAS.glob("*.toml"))

    @classmethod
    def shipped_schema_versions(cls) -> frozenset[str]:
        """The version each shipped schema names in its first line ('# nwexpress schema vN:'): the versions a template key is listed for.

        The file name is not a version: a schema is named by its kind, and the version lives in the schema as data.
        """
        return frozenset(
            version
            for path in cls.SCHEMAS.glob("*.toml")
            if (version := LengthFloors.declared_version(path.read_bytes())) is not None
        )
