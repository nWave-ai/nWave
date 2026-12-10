"""Read explicitly rooted brand assets without ambient discovery: the nwdes refusal words over the generic reader."""

from pathlib import Path

from nwcore.adapters.file_read import decode_utf8 as decode_bytes
from nwcore.adapters.file_read import read_bytes
from nwcore.result.checks import refuse
from nwdes.shell.ports import AssetMissing, AssetUnreadable


def _asset_unreadable(path: str, reason: str) -> AssetUnreadable:
    failure = refuse(
        f"AssetUnreadable: {path}",
        reason,
        "Make the named installed asset readable.",
    )
    return AssetUnreadable(failure.refusal)


def _asset_undecodable(path: str, reason: str) -> AssetUnreadable:
    failure = refuse(
        f"AssetUnreadable: {path}",
        reason,
        "Supply the named asset as readable UTF-8.",
    )
    return AssetUnreadable(failure.refusal)


def read_asset(root: str, relative: str) -> bytes | AssetMissing | AssetUnreadable:
    return read_bytes(Path(root) / relative, AssetMissing, _asset_unreadable)


def decode_utf8(raw: bytes, path: str):
    return decode_bytes(raw, path, _asset_undecodable)
