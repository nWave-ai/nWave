"""Undo of a file the open created or overwrote: the trunk guard and each commit-hook file.

One protocol for every file kind. No step writes through a name, writes into an inode it has not claimed, or follows a link.

1. Claim: the name is renamed to a private name in the same folder. A rename moves the object the name holds at that moment; it
   never follows what the name may point to later.
2. Verify: resource_identity.still_ours is asked of the claimed object, with the fingerprint recorded when the open created it.
3. Act, when the object is ours. A file the open created is unlinked (the claim). A file the open overwrote gets its prior bytes
   written into a new private file, which is put at the name without replacing anything; the claim is then unlinked.
4. Give back, when the object is not ours. It is put back at the name without replacing anything. If the name was taken again in
   the meantime, the object stays under its claim name, and the refusal names both.

A name that is absent is nothing to undo. Hard links keep their bytes: the claim removes one name, never the inode. The private
names are derived from a token that tests can fix (token_source), and at_seam is the hook the claim sequence exposes so that a
test can act at the exact step.
"""

from __future__ import annotations

import ctypes
import errno
import os
import secrets
import stat
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

from nwcore.lane.open import resource_identity as identity
from nwcore.lane.open.records import exact_bool, exact_value, safe_text


if TYPE_CHECKING:
    from pathlib import Path

KEPT_REASON = "no longer the one this open made, so it is left in place"
_AT_FDCWD = -100
_RENAME_NOREPLACE = 1


@dataclass(frozen=True)
class Remains:
    """What an undo of a file left in place: the reason, and the private names that hold an object (empty when none)."""

    reason: str
    held: tuple[str, ...] = ()


def token_source() -> str:
    """A token for private names. Tests replace it to make the names known."""
    return secrets.token_hex(8)


def at_seam(stage: str, path: Path) -> None:
    """A hook point of the claim sequence: 'claimed' after the rename, 'verified' after the identity check and before the act.
    It does nothing; a test replaces it to act at the exact step."""
    return None


def undo(
    kind: str,
    path: Path,
    fingerprint: tuple[object, ...] | None,
    before: tuple[bytes, int] | None,
) -> Remains | None:
    """Undoes one file the open created (before is None) or overwrote (before is its prior bytes and mode). None when the file
    is undone or was absent; otherwise what remains, and where."""
    token = token_source()
    claim = _private(path, token, "claim")
    try:
        rename_no_replace(path, claim)
    except FileNotFoundError:
        return None
    except FileExistsError:
        return Remains(
            f"{safe_text(path.name)} kept: its claim name {safe_text(claim.name)} is taken by another object",
            (claim.name,),
        )
    at_seam("claimed", path)
    if not identity.still_ours(identity.Resource(kind, claim), fingerprint):
        return _give_back(path, claim)
    at_seam("verified", path)
    if before is None:
        return _drop(path, claim)
    return _restore(path, claim, before, token)


def _private(path: Path, token: str, suffix: str) -> Path:
    return path.with_name(
        f"{safe_text(path.name)}.{safe_text(token)}.{safe_text(suffix)}"
    )


def _unlink(path: Path) -> None:
    exact_value(path.unlink(), type(None))


def _give_back(path: Path, claim: Path) -> Remains:
    try:
        _place(claim, path)
    except OSError as error:
        if isinstance(error, FileExistsError):
            return Remains(
                f"{safe_text(path.name)} was taken again; the object it held is kept as {safe_text(claim.name)}",
                (claim.name,),
            )
        return Remains(
            f"{safe_text(claim.name)} kept: {safe_text(error)}", (claim.name,)
        )
    return Remains(KEPT_REASON)


def _drop(path: Path, claim: Path) -> Remains | None:
    try:
        _unlink(claim)
    except OSError as error:
        return Remains(
            f"{safe_text(claim.name)} kept: {safe_text(error)}", (claim.name,)
        )
    if exact_bool(os.path.lexists(path), "presence answer"):
        return Remains(KEPT_REASON)
    return None


def _restore(
    path: Path, claim: Path, before: tuple[bytes, int], token: str
) -> Remains | None:
    content, mode = before
    prior = _private(path, token, "restore")
    try:
        _write_new(prior, content, stat.S_IMODE(mode))
    except OSError as error:
        return Remains(
            f"{safe_text(claim.name)} kept: the prior bytes could not be written: {safe_text(error)}",
            (claim.name,),
        )
    try:
        _place(prior, path)
    except OSError as error:
        if isinstance(error, FileExistsError):
            reason = f"the prior bytes are kept as {safe_text(prior.name)}; {safe_text(path.name)} was taken again"
        else:
            reason = f"the prior bytes are kept as {safe_text(prior.name)}: {safe_text(error)}"
        return Remains(
            f"{safe_text(reason)}; the installed object is kept as {safe_text(claim.name)}",
            (prior.name, claim.name),
        )
    try:
        _unlink(claim)
    except OSError as error:
        return Remains(
            f"{safe_text(claim.name)} kept: {safe_text(error)}", (claim.name,)
        )
    return None


def _write_new(path: Path, content: bytes, mode: int) -> None:
    """Writes a new private file: created exclusively, never following a link, synced, with the prior mode. A failed write
    removes the partial file."""
    descriptor = exact_value(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600),
        int,
    )
    try:
        view = memoryview(content)
        while view:
            written = exact_value(os.write(descriptor, view), int)
            view = view[written:]
        exact_value(os.fsync(descriptor), type(None))
        exact_value(os.fchmod(descriptor, mode), type(None))
    except OSError:
        exact_value(os.close(descriptor), type(None))
        _unlink(path)
        raise
    exact_value(os.close(descriptor), type(None))


def _place(source: Path, target: Path) -> None:
    """Gives source the name target, and fails with FileExistsError when target exists. A file is hard-linked (a link, never
    followed) and the source name removed. A directory cannot be hard-linked, so it is moved with renameat2 RENAME_NOREPLACE."""
    status = exact_value(os.lstat(source), os.stat_result)
    if stat.S_ISDIR(status.st_mode):
        rename_no_replace(source, target)
        return
    exact_value(os.link(source, target, follow_symlinks=False), type(None))
    _unlink(source)


# The one no-replace rename of the protocol. Two implementations, chosen by platform: Linux renameat2 with RENAME_NOREPLACE (1), and
# macOS renamex_np with RENAME_EXCL (0x4). The macOS call is NOT run on macOS by the tests here: they inject a library object with the
# same attribute names (design.md, row D11). A platform with neither has no undo, so the open refuses before its first write.
_RENAME_EXCL = 0x4


def _platform() -> str:
    return sys.platform


def _library() -> object:
    return ctypes.CDLL(None, use_errno=True)


def _rename_linux(function: object, source: bytes, target: bytes) -> int:
    return function(_AT_FDCWD, source, _AT_FDCWD, target, _RENAME_NOREPLACE)


def _rename_macos(function: object, source: bytes, target: bytes) -> int:
    return function(source, target, _RENAME_EXCL)


# platform -> (the symbol the library must export, the call that uses it)
_SEAMS: dict[str, tuple[str, object]] = {
    "linux": ("renameat2", _rename_linux),
    "darwin": ("renamex_np", _rename_macos),
}


def rename_no_replace(source: Path, target: Path) -> None:
    """Renames source to target, and fails with FileExistsError when target exists. Never replaces a name."""
    seam = _SEAMS.get(_platform())
    if seam is None:
        raise OSError(
            errno.ENOSYS, "no no-replace rename on this platform", safe_text(target)
        )
    symbol, call = seam
    try:
        function = getattr(_library(), symbol)
    except AttributeError:
        raise OSError(
            errno.ENOSYS, f"{safe_text(symbol)} is not available", safe_text(target)
        ) from None
    source_bytes = exact_value(os.fsencode(source), bytes)
    target_bytes = exact_value(os.fsencode(target), bytes)
    if exact_value(call(function, source_bytes, target_bytes), int) != 0:
        number = ctypes.get_errno()
        raise OSError(number, exact_value(os.strerror(number), str), safe_text(target))


def capable(folder: Path) -> bool:
    """True only when the platform's no-replace rename is present, refuses to replace an existing name, and renames onto an absent
    name. The probe makes private names in folder (the hook directory of the checkout, where the claims happen). It removes only the
    names it created or moved itself: a name another actor holds is never touched. A probe that runs and fails is False. A probe whose
    names cannot be made at all, or that finds a name already taken, is True: it says nothing about the platform, and the open's own
    writes into the same folder refuse with their own words."""
    seam = _SEAMS.get(_platform())
    if seam is None:
        return False
    try:
        getattr(_library(), seam[0])
    except AttributeError:
        return False
    token = token_source()
    first = folder / f".capability-probe.{safe_text(token)}.a"
    second = folder / f".capability-probe.{safe_text(token)}.b"
    third = folder / f".capability-probe.{safe_text(token)}.c"
    ours: list[Path] = []
    try:
        return _probe(first, second, third, ours)
    finally:
        _remove_ours(ours)


def _probe(first: Path, second: Path, third: Path, ours: list[Path]) -> bool:
    """Each name is recorded in ours at the moment this probe creates it or moves an object onto it."""
    try:
        _create_ours(first, ours)
        _create_ours(second, ours)
    except OSError:
        return True
    try:
        rename_no_replace(first, second)
    except FileExistsError:
        pass
    except OSError:
        return False
    else:
        return False
    if not (_present(first) and _present(second)):
        return False
    if _present(third):
        return True
    try:
        rename_no_replace(first, third)
    except FileExistsError:
        return _present(third)
    except OSError:
        return False
    ours.append(third)
    return _present(third) and not _present(first)


def _create_ours(path: Path, ours: list[Path]) -> None:
    """Creates a private name exclusively and records it. An existing name makes the open fail, and it is not recorded."""
    descriptor = exact_value(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600),
        int,
    )
    exact_value(os.close(descriptor), type(None))
    ours.append(path)


def _present(path: Path) -> bool:
    return exact_bool(os.path.lexists(path), "probe presence answer")


def _remove_ours(ours: list[Path]) -> None:
    """Removes the probe names this probe made that still exist. A name it cannot remove is left and does not change the answer."""
    for name in ours:
        if _present(name):
            try:
                _unlink(name)
            except OSError:
                pass
