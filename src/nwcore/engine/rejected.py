"""The engine's refusal: the payload it decided, handed back unchanged. The engine does not read the payload.

nwcore.result.Refused carries only text defects, so it cannot hand back the caller's own refusal object. This carrier
holds any object; the caller that built the payload decides its wording.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Rejected:
    payload: object
