"""Folder-relative file calls on Windows: a name is created, checked and renamed relative to the handle of its folder.

A folder is opened once as a handle. Every name under it is created, renamed or checked relative to that handle through the
native file calls (ntdll), so a path that another process changes after the folder was opened cannot redirect the call. A name
that is a symbolic link, a junction or a mount point is opened as the link itself (FILE_OPEN_REPARSE_POINT) and refused by its
attribute, so no call follows it. The root folder is opened as the path names it, as the descriptor walk opens it.

Handles are integers. A call that fails raises FileExistsError (the name is taken), FileNotFoundError (the name is missing) or
OSError, with the operation and the NTSTATUS value. Only this module makes these calls, and nwcore.adapters.host_platform decides
whether a host uses them.

Not verified on a Windows system from this development host. The calls are exercised only through the simulated platform of the
suite that drives the tool, which replaces these functions by POSIX ones; the real-system tests of that suite run these calls on
a Windows runner and are pending that run.
"""

from __future__ import annotations

import ctypes
import functools
import struct


_POINTER = ctypes.sizeof(ctypes.c_void_p)
_PTR = "<Q" if _POINTER == 8 else "<I"
_INVALID_HANDLE = ctypes.c_void_p(-1).value
_WRITE_CHUNK = 1 << 20
_BY_HANDLE_INFORMATION_SIZE = 52

_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_SYNCHRONIZE = 0x00100000
_DELETE = 0x00010000
_FILE_LIST_DIRECTORY = 0x0001
_FILE_TRAVERSE = 0x0020
_FILE_READ_ATTRIBUTES = 0x0080
_FILE_SHARE_ALL = 0x0007
_FILE_ATTRIBUTE_NORMAL = 0x0080
# FILE_ATTRIBUTE_REPARSE_POINT: a symbolic link, junction or mount point (Windows documents the value 0x400). The one owner.
FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
_FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
_OPEN_EXISTING = 3
_FILE_OPEN = 1
_FILE_CREATE = 2
_FILE_OPEN_IF = 3
_FILE_DIRECTORY_FILE = 0x00000001
_FILE_NON_DIRECTORY_FILE = 0x00000040
_FILE_SYNCHRONOUS_IO_NONALERT = 0x00000020
_FILE_OPEN_REPARSE_POINT = 0x00200000
_OBJ_CASE_INSENSITIVE = 0x00000040
_FILE_RENAME_INFORMATION = 10
_FILE_DISPOSITION_INFORMATION = 13
_STATUS_OBJECT_NAME_COLLISION = 0xC0000035
_STATUS_OBJECT_NAME_NOT_FOUND = 0xC0000034
_STATUS_OBJECT_PATH_NOT_FOUND = 0xC000003A
_STATUS_ACCESS_DENIED = 0xC0000022


@functools.cache
def _libraries() -> tuple[ctypes.WinDLL, ctypes.WinDLL]:
    ntdll = ctypes.WinDLL("ntdll")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll.NtCreateFile.argtypes = [
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
    ]
    ntdll.NtCreateFile.restype = ctypes.c_long
    ntdll.NtSetInformationFile.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
    ]
    ntdll.NtSetInformationFile.restype = ctypes.c_long
    kernel32.CreateFileW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
    ]
    kernel32.CreateFileW.restype = ctypes.c_void_p
    kernel32.GetFileInformationByHandle.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    kernel32.GetFileInformationByHandle.restype = ctypes.c_int
    kernel32.WriteFile.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.c_void_p,
    ]
    kernel32.WriteFile.restype = ctypes.c_int
    kernel32.FlushFileBuffers.argtypes = [ctypes.c_void_p]
    kernel32.FlushFileBuffers.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_int
    return ntdll, kernel32


def open_root(path: str) -> int:
    """A handle to the folder the path names. The root may be reached through a link, as the descriptor walk allows."""
    _, kernel32 = _libraries()
    handle = kernel32.CreateFileW(
        path,
        _GENERIC_READ
        | _FILE_LIST_DIRECTORY
        | _FILE_TRAVERSE
        | _FILE_READ_ATTRIBUTES
        | _SYNCHRONIZE,
        _FILE_SHARE_ALL,
        None,
        _OPEN_EXISTING,
        _FILE_FLAG_BACKUP_SEMANTICS,
        None,
    )
    if handle in (None, _INVALID_HANDLE):
        raise ctypes.WinError(ctypes.get_last_error())
    return handle


def open_child(folder: int, name: str, *, create: bool) -> int:
    """A handle to a folder under folder, made first when create is true. A link under the name is refused, never followed."""
    handle = _open_relative(
        folder,
        name,
        _FILE_LIST_DIRECTORY | _FILE_TRAVERSE | _FILE_READ_ATTRIBUTES | _SYNCHRONIZE,
        _FILE_OPEN_IF if create else _FILE_OPEN,
        _FILE_DIRECTORY_FILE | _FILE_OPEN_REPARSE_POINT | _FILE_SYNCHRONOUS_IO_NONALERT,
    )
    try:
        if _attributes(handle) & FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError(
                f"'{name}' is a symbolic link, junction or mount point; nothing is written through it"
            )
    except BaseException:
        close(handle)
        raise
    return handle


def create_file(folder: int, name: str) -> int:
    """A handle to a new file under folder; FileExistsError when the name is taken. The handle may later be renamed or removed."""
    return _open_relative(
        folder,
        name,
        _GENERIC_WRITE | _DELETE | _SYNCHRONIZE,
        _FILE_CREATE,
        _FILE_NON_DIRECTORY_FILE
        | _FILE_OPEN_REPARSE_POINT
        | _FILE_SYNCHRONOUS_IO_NONALERT,
    )


def entry_exists(folder: int, name: str) -> bool:
    """Whether anything is at the name under folder, a link included; the check does not follow a link."""
    try:
        handle = _open_relative(
            folder,
            name,
            _FILE_READ_ATTRIBUTES | _SYNCHRONIZE,
            _FILE_OPEN,
            _FILE_OPEN_REPARSE_POINT | _FILE_SYNCHRONOUS_IO_NONALERT,
        )
    except FileNotFoundError:
        return False
    close(handle)
    return True


def write_all(handle: int, data: bytes) -> None:
    _, kernel32 = _libraries()
    view = memoryview(data)
    while view:
        chunk = bytes(view[:_WRITE_CHUNK])
        buffer = ctypes.create_string_buffer(chunk, len(chunk))
        written = ctypes.c_uint32()
        if not kernel32.WriteFile(
            handle, buffer, len(chunk), ctypes.byref(written), None
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        if written.value == 0:
            raise OSError("the file accepted no bytes")
        view = view[written.value :]


def flush(handle: int) -> None:
    _, kernel32 = _libraries()
    if not kernel32.FlushFileBuffers(handle):
        raise ctypes.WinError(ctypes.get_last_error())


def publish(folder: int, handle: int, name: str, *, replace: bool) -> None:
    """Gives the open file the name under folder, relative to folder's handle. replace=False fails with FileExistsError when the
    name is taken; replace=True replaces it."""
    ntdll, _ = _libraries()
    text = _name(name).encode("utf-16-le")
    offset = 2 * _POINTER + 4
    info = bytearray(offset + len(text))
    info[0] = 1 if replace else 0
    struct.pack_into(_PTR, info, _POINTER, folder)
    struct.pack_into("<I", info, 2 * _POINTER, len(text))
    info[offset:] = text
    buffer = ctypes.create_string_buffer(bytes(info), len(info))
    _check(
        ntdll.NtSetInformationFile(
            handle, _io_status(), buffer, len(info), _FILE_RENAME_INFORMATION
        ),
        f"publish '{name}'",
    )


def discard(handle: int) -> None:
    """Removes the file the handle holds, when the handle is closed. Used for a temporary file that was not published."""
    ntdll, _ = _libraries()
    disposition = ctypes.create_string_buffer(b"\x01", 1)
    _check(
        ntdll.NtSetInformationFile(
            handle, _io_status(), disposition, 1, _FILE_DISPOSITION_INFORMATION
        ),
        "remove a temporary file",
    )


def close(handle: int) -> None:
    _, kernel32 = _libraries()
    kernel32.CloseHandle(handle)


def _open_relative(
    folder: int, name: str, access: int, disposition: int, options: int
) -> int:
    ntdll, _ = _libraries()
    text = _name(name)
    text_buffer = ctypes.create_unicode_buffer(text)
    unicode = _unicode_string(text, ctypes.addressof(text_buffer))
    unicode_buffer = ctypes.create_string_buffer(unicode, len(unicode))
    attributes = _object_attributes(folder, ctypes.addressof(unicode_buffer))
    attributes_buffer = ctypes.create_string_buffer(attributes, len(attributes))
    handle = ctypes.c_void_p()
    _check(
        ntdll.NtCreateFile(
            ctypes.byref(handle),
            access,
            attributes_buffer,
            _io_status(),
            None,
            _FILE_ATTRIBUTE_NORMAL,
            _FILE_SHARE_ALL,
            disposition,
            options,
            None,
            0,
        ),
        f"open '{name}'",
    )
    return handle.value


def _unicode_string(text: str, address: int) -> bytes:
    """A UNICODE_STRING over the UTF-16 units of text. Length counts bytes of UTF-16, so a character outside the Basic
    Multilingual Plane (two code units) counts four bytes, not two."""
    data = bytearray(2 * _POINTER)
    length = len(text.encode("utf-16-le"))
    struct.pack_into("<HH", data, 0, length, length + 2)
    struct.pack_into(_PTR, data, _POINTER, address)
    return bytes(data)


def _object_attributes(folder: int, unicode_address: int) -> bytes:
    data = bytearray(6 * _POINTER)
    struct.pack_into("<I", data, 0, len(data))
    struct.pack_into(_PTR, data, _POINTER, folder)
    struct.pack_into(_PTR, data, 2 * _POINTER, unicode_address)
    struct.pack_into("<I", data, 3 * _POINTER, _OBJ_CASE_INSENSITIVE)
    return bytes(data)


def _io_status() -> ctypes.Array[ctypes.c_char]:
    return ctypes.create_string_buffer(2 * _POINTER)


def _attributes(handle: int) -> int:
    _, kernel32 = _libraries()
    info = ctypes.create_string_buffer(_BY_HANDLE_INFORMATION_SIZE)
    if not kernel32.GetFileInformationByHandle(handle, info):
        raise ctypes.WinError(ctypes.get_last_error())
    return struct.unpack_from("<I", info, 0)[0]


def _name(name: str) -> str:
    if not name or name in (".", "..") or any(char in name for char in "\\/:"):
        raise ValueError(
            f"WHAT: '{name}' is not one file name. WHY: a call relative to a folder takes one name in that folder; a separator or a "
            "drive would reach another folder. HOW: pass the name of one entry; the caller splits the declared path on '/'."
        )
    return name


def _check(status: int, what: str) -> None:
    code = status & 0xFFFFFFFF
    if code == 0:
        return
    if code == _STATUS_OBJECT_NAME_COLLISION:
        raise FileExistsError(f"{what} failed: the name is already taken")
    if code in (_STATUS_OBJECT_NAME_NOT_FOUND, _STATUS_OBJECT_PATH_NOT_FOUND):
        raise FileNotFoundError(f"{what} failed: the name is missing")
    if code == _STATUS_ACCESS_DENIED:
        raise PermissionError(f"{what} failed: access is denied")
    raise OSError(f"{what} failed: NTSTATUS 0x{code:08X}")
