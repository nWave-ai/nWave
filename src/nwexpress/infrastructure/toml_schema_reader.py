"""The source boundary of the workflow file: its bytes in, the engine Mode out.

The retired-schema check runs first, on the bytes, as it always did. Every other declaration is checked by nwcore.mode,
which refuses a malformed file with the wording of the legacy reader. The engine is imported where a verb reads the
workflow, so a command that never reads it does not load it.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwexpress.domain.engine_outcome import unwrap
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.domain.retired_schema import retired_name, retired_refusal
from nwexpress.infrastructure.current_schema_reader import shipped_current_schema


if TYPE_CHECKING:
    from nwcore.mode import Mode


class TomlSchemaReader:
    def load(self, path: Path) -> bytes:
        """The bytes of the workflow file, read once; the caller hands them to read_mode."""
        try:
            return path.read_bytes()
        except OSError as error:
            raise self._invalid(f"{path} cannot be read as TOML: {error}") from None

    def read_mode(self, content: bytes, path: Path) -> Mode:
        """The engine mode of the bytes of the file at path, which the caller read once."""
        from nwcore.domain.rigor.limit_keys import LimitKeys
        from nwcore.mode import CORE_KINDS, Mode

        retired = retired_name(content)
        if retired is not None:
            raise self._retired(retired)
        return unwrap(
            Mode.parse(content, str(path), CORE_KINDS, LimitKeys.names()),
            RefusalId.CONFIGURATION_MALFORMED,
        )

    @staticmethod
    def _retired(name: str) -> Refusal:
        current = shipped_current_schema().name
        return retired_refusal(
            name,
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            how=f"redo the delivery with the successor schema {current}: nwexpress init --feature <feature> --repo-root <repository root>, or read this workspace with an earlier nwave-ai release that still ships {name}",
        )

    @staticmethod
    def _invalid(message: str) -> Refusal:
        return Refusal(
            refusal_id=RefusalId.CONFIGURATION_MALFORMED,
            what=f"schema is invalid: {message}",
            why="every record is checked against the schema copied at init, so a wrong declaration would be enforced wrongly",
        )
