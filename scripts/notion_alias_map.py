#!/usr/bin/env python3
"""Private alias-map loading and in-memory suggestions; never approves content."""
from __future__ import annotations

import ctypes
import json
import os
import re
import stat
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
MAX_FILE_BYTES = 100_000
MAX_MAPPINGS = 500
MAX_TEXT = 20_000


class AliasMapError(Exception):
    """Content-free error safe to display."""


def _windows_private_handle(handle, *, require_private=True):
    """Verify ownership and, by default, a protected DACL granting only the user."""
    import msvcrt
    from ctypes import wintypes

    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    pointer = ctypes.c_void_p
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi.OpenProcessToken.restype = wintypes.BOOL
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, pointer, wintypes.DWORD,
                                           ctypes.POINTER(wintypes.DWORD)]
    advapi.GetTokenInformation.restype = wintypes.BOOL
    advapi.GetSecurityInfo.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.DWORD,
                                      ctypes.POINTER(pointer), ctypes.POINTER(pointer),
                                      ctypes.POINTER(pointer), ctypes.POINTER(pointer), ctypes.POINTER(pointer)]
    advapi.GetSecurityInfo.restype = wintypes.DWORD
    advapi.GetSecurityDescriptorControl.argtypes = [pointer, ctypes.POINTER(wintypes.WORD),
                                                     ctypes.POINTER(wintypes.DWORD)]
    advapi.GetSecurityDescriptorControl.restype = wintypes.BOOL
    advapi.GetAclInformation.argtypes = [pointer, pointer, wintypes.DWORD, ctypes.c_int]
    advapi.GetAclInformation.restype = wintypes.BOOL
    advapi.GetAce.argtypes = [pointer, wintypes.DWORD, ctypes.POINTER(pointer)]
    advapi.GetAce.restype = wintypes.BOOL
    advapi.EqualSid.argtypes = [pointer, pointer]
    advapi.EqualSid.restype = wintypes.BOOL
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.LocalFree.argtypes = [pointer]
    kernel.LocalFree.restype = pointer

    class AclSize(ctypes.Structure):
        _fields_ = [("count", wintypes.DWORD), ("used", wintypes.DWORD), ("free", wintypes.DWORD)]

    token = wintypes.HANDLE()
    descriptor, owner, dacl = pointer(), pointer(), pointer()
    try:
        if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
            raise AliasMapError("Cannot verify private map access")
        needed = wintypes.DWORD()
        advapi.GetTokenInformation(token, 1, None, 0, ctypes.byref(needed))
        if not needed.value or needed.value > 65536:
            raise AliasMapError("Cannot verify private map access")
        info = ctypes.create_string_buffer(needed.value)
        if not advapi.GetTokenInformation(token, 1, info, needed.value, ctypes.byref(needed)):
            raise AliasMapError("Cannot verify private map access")
        current_sid = ctypes.cast(info, ctypes.POINTER(pointer))[0]
        result = advapi.GetSecurityInfo(msvcrt.get_osfhandle(handle), 1, 0x5,
                                        ctypes.byref(owner), None, ctypes.byref(dacl), None,
                                        ctypes.byref(descriptor))
        if result != 0 or not owner.value or not advapi.EqualSid(owner, current_sid):
            raise AliasMapError("Private map ownership is unsafe")
        if not require_private:
            return
        control, revision = wintypes.WORD(), wintypes.DWORD()
        if (not dacl.value or
                not advapi.GetSecurityDescriptorControl(descriptor, ctypes.byref(control), ctypes.byref(revision)) or
                not control.value & 0x1000):
            raise AliasMapError("Private map ownership or permissions are unsafe")
        size = AclSize()
        if not advapi.GetAclInformation(dacl, ctypes.byref(size), ctypes.sizeof(size), 2) or not size.count:
            raise AliasMapError("Private map permissions are unsafe")
        for index in range(size.count):
            ace = pointer()
            if not advapi.GetAce(dacl, index, ctypes.byref(ace)) or not ace.value:
                raise AliasMapError("Cannot verify private map permissions")
            header = ctypes.string_at(ace, 2)
            if header[0] != 0 or header[1] & 0x10 or not advapi.EqualSid(ace.value + 8, current_sid):
                raise AliasMapError("Private map permissions are unsafe")
    finally:
        if descriptor.value:
            kernel.LocalFree(descriptor)
        if token.value:
            kernel.CloseHandle(token)


def _final_path(handle):
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetFinalPathNameByHandleW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
    kernel.GetFinalPathNameByHandleW.restype = wintypes.DWORD
    native = msvcrt.get_osfhandle(handle)
    size = kernel.GetFinalPathNameByHandleW(native, None, 0, 0)
    if not size or size > 32768:
        raise AliasMapError("Cannot verify private map location")
    buffer = ctypes.create_unicode_buffer(size + 1)
    length = kernel.GetFinalPathNameByHandleW(native, buffer, len(buffer), 0)
    if not length or length >= len(buffer):
        raise AliasMapError("Cannot verify private map location")
    value = buffer.value
    if value.startswith("\\\\?\\UNC\\"):
        raise AliasMapError("Private map must be on a local drive")
    if value.startswith("\\\\?\\"):
        value = value[4:]
    return Path(value)


def _outside_repositories(path):
    path = path.resolve()
    if path.is_relative_to(ROOT.resolve()):
        return False
    return not any((parent / ".git").exists() for parent in path.parents)


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AliasMapError("Invalid private map")
        result[key] = value
    return result


def open_private(path, *, writable=False, max_bytes=MAX_FILE_BYTES):
    """Open and verify a user-only file outside repositories; caller owns the descriptor."""
    if os.name != "nt":
        raise AliasMapError("Private file permission verification requires Windows")
    if not isinstance(path, Path) or not path.is_absolute():
        raise AliasMapError("Invalid private file configuration")
    fd = None
    try:
        fd = os.open(path, (os.O_RDWR if writable else os.O_RDONLY) | os.O_BINARY | os.O_NOINHERIT)
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > max_bytes
                or not _outside_repositories(_final_path(fd))):
            raise AliasMapError("Invalid private file location")
        _windows_private_handle(fd)
        result, fd = fd, None
        return result
    except OSError:
        raise AliasMapError("Cannot open private file") from None
    finally:
        if fd is not None:
            os.close(fd)


def load_map(path, allowed_aliases):
    """Load an explicitly configured private file outside this checkout."""
    fd = open_private(path)
    try:
        with os.fdopen(fd, "rb") as handle:
            fd = None
            data = handle.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            raise AliasMapError("Invalid private map")
        try:
            obj = json.loads(data, object_pairs_hook=_unique_pairs)
        except (ValueError, UnicodeDecodeError, RecursionError):
            raise AliasMapError("Invalid private map") from None
        return validate_map(obj, allowed_aliases)
    except OSError:
        raise AliasMapError("Cannot read private file") from None
    finally:
        if fd is not None:
            os.close(fd)


def validate_map(obj, allowed_aliases):
    if (not isinstance(obj, dict) or set(obj) != {"schema_version", "mappings"}
            or type(obj["schema_version"]) is not int or obj["schema_version"] != 1
            or not isinstance(obj["mappings"], list) or len(obj["mappings"]) > MAX_MAPPINGS
            or not isinstance(allowed_aliases, set)):
        raise AliasMapError("Invalid private map")
    result, seen = [], set()
    for entry in obj["mappings"]:
        if not isinstance(entry, dict) or set(entry) != {"name", "alias"}:
            raise AliasMapError("Invalid private map")
        name, alias = entry["name"], entry["alias"]
        if (not isinstance(name, str) or len(name) > 200
                or not isinstance(alias, str) or alias not in allowed_aliases
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]{0,15}", alias)):
            raise AliasMapError("Invalid private map")
        if not name.strip():
            continue
        if any(unicodedata.category(char).startswith("C") for char in name):
            raise AliasMapError("Invalid private map")
        name = unicodedata.normalize("NFKC", name).strip()
        key = name.casefold()
        if not key or key in seen:
            raise AliasMapError("Ambiguous private map")
        seen.add(key)
        result.append((name, alias))
    return tuple(sorted(result, key=lambda pair: pair[0].casefold()))


def suggest(text, mappings):
    """Return an in-memory proposal; all proposals require human review."""
    if not isinstance(text, str) or len(text) > MAX_TEXT:
        raise AliasMapError("Invalid input content")
    text = unicodedata.normalize("NFKC", text)
    matches = []
    for name, alias in mappings:
        pattern = re.compile(r"(?=((?<!\w)" + re.escape(name) + r"(?!\w)))", re.IGNORECASE)
        matches.extend((*match.span(1), alias) for match in pattern.finditer(text))
    matches.sort()
    merged = []
    for start, end, alias in matches:
        if merged and start < merged[-1][1]:
            previous_start, previous_end, previous_alias = merged[-1]
            if alias != previous_alias:
                return {"status": "ambiguous", "text": None, "review_required": True}
            merged[-1] = (previous_start, max(previous_end, end), alias)
        else:
            merged.append((start, end, alias))
    for start, end, alias in reversed(merged):
        text = text[:start] + alias + text[end:]
    return {"status": "proposed", "text": text, "review_required": True}
