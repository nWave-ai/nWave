from __future__ import annotations

from nwcore.domain.documents.unchanged import Unchanged
from nwcore.domain.documents.write import Write


WritePlan = tuple[Write | Unchanged, ...]
