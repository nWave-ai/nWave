"""The document strategy of the state store: the whole state is one document, replaced atomically by each admitted record.

apply is one exclusive session: it takes the lock the caller names, reads the state, folds the record and writes the
document, in that order, before any other writer of the same lock proceeds. The lock is taken on lock_path, which the
caller gives as the document path itself when the document must be the only file a write creates (nwdes), so no sidecar
file appears. The write is the engine's one atomic write (write_atomic): a reader, which takes no lock, sees the old
document or the new one.

Two document kinds. JSON (raw=False): an absent document is the empty state and the codecs read and write JSON values.
Raw (raw=True): the codecs read and write bytes; decode receives the bytes, or the missing or unreadable value that the
caller's missing and unreadable constructors build from the operating system's failure, so the caller keeps its typed
refusals; empty is not used.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Generic, TypeVar

from nwcore.adapters.atomic_writes import write_atomic
from nwcore.adapters.file_lock import FileLock
from nwcore.adapters.file_read import read_bytes
from nwcore.adapters.storage.atomic_json import read_json, write_json


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


S = TypeVar("S")
R = TypeVar("R")


class DocumentStateStore(Generic[S, R]):
    def __init__(  # noqa: PLR0913 - each value is one declared part of the store: where, under which lock, the empty state, the fold, the two codecs, the document kind and its typed failures
        self,
        path: Path,
        lock_path: Path | None,
        *,
        empty: S | None,
        fold: Callable[[S, R], S],
        decode: Callable[[Any], S],
        encode: Callable[[S], Any],
        raw: bool = False,
        missing: Callable[[str, str], Any] | None = None,
        unreadable: Callable[[str, str], Any] | None = None,
    ) -> None:
        if raw and (missing is None or unreadable is None):
            raise ValueError(
                "A raw document store names its missing and unreadable values"
            )
        self._path = path
        self._lock_path = lock_path
        self._empty = empty
        self._fold = fold
        self._decode = decode
        self._encode = encode
        self._raw = raw
        self._missing = missing
        self._unreadable = unreadable

    def read(self) -> S:
        if self._raw:
            assert self._missing is not None and self._unreadable is not None
            return self._decode(read_bytes(self._path, self._missing, self._unreadable))
        document = read_json(self._path)
        if document is None:
            return self._empty  # type: ignore[return-value]
        return self._decode(document)

    def apply(self, record: R) -> S:
        if self._lock_path is None:
            return self._commit(record)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        if self._path.is_dir():
            return self._commit(record)
        with FileLock().exclusive(str(self._lock_path)):
            return self._commit(record)

    def _commit(self, record: R) -> S:
        state = self._fold(self.read(), record)
        if self._raw:
            write_atomic(self._path, self._encode(state))
        else:
            write_json(self._path, self._encode(state))
        return state
