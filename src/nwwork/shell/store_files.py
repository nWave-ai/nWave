"""The record files on disk: each record is replaced whole, by a temporary file renamed over it.

A reader therefore sees one whole file or the other, never a part. The temporary file is removed when
the rename does not happen. Callers hold the store lock while they write.
"""

import json
import os
import tempfile
from pathlib import Path

from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused


def encode_document(document: dict[str, object]) -> bytes:
    return (
        json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")


def write_document(path: Path, document: dict[str, object]) -> Built[None] | Refused:
    data = encode_document(document)
    temporary: str | None = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(
            dir=path.parent, prefix=path.name + ".", suffix=".tmp"
        )
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        Path(temporary).chmod(0o644)
        Path(temporary).replace(path)
        temporary = None
    except OSError as error:
        return refuse(
            f"RecordNotWritten: {path}",
            f"The record could not be written: {error}.",
            "Make the store folder writable and run the command again; nothing was changed.",
        )
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
    return Built(None)
