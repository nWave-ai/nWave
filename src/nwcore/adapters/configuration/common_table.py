"""The common key table: the common rows assembled over the limits catalog they read, once per process.

The table is built at import without touching the catalog: each check reads its catalog entry when it runs, so a
program that only imports the configuration (help, for one) opens no file. The table itself is pure
(nwcore.domain.configuration).
"""

from __future__ import annotations

import functools

from nwcore.adapters.rigor.limits_catalog import LimitsCatalog
from nwcore.domain.configuration.common_rows import COMMON_ROWS
from nwcore.domain.configuration.key_table import KeyTable


_catalog = functools.cache(LimitsCatalog.read)


@functools.cache
def common_key_table() -> KeyTable:
    return KeyTable.of(COMMON_ROWS, limits=_catalog)
