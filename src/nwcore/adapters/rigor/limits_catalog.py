"""The one reader of the limits catalog: the file beside the nwcore package, read here and parsed by the domain.

This adapter is the only code that touches the catalog file. Its text goes to Limits.parse, which decides the value or the
refusal; a missing or unreadable file is a refusal, never a default.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.domain.rigor.limits import Limits
from nwcore.domain.rigor.limits_refusal import LimitsRefusal


if TYPE_CHECKING:
    from nwcore.result.outcome import Built, Refused


CATALOG_PATH = Path(__file__).resolve().parents[2] / "rigor" / "limits.json"


class LimitsCatalog:
    """Reads the shipped catalog file; stateless, so the one static method is the whole adapter."""

    @staticmethod
    def read() -> Built[Limits] | Refused:
        try:
            text = CATALOG_PATH.read_text(encoding="utf-8")
        except FileNotFoundError:
            return LimitsRefusal.missing()
        except (OSError, UnicodeDecodeError):
            return LimitsRefusal.damaged("the file cannot be read as UTF-8 text")
        return Limits.parse(text)
