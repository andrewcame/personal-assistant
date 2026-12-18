#!/usr/bin/env python3
"""Windows-only protected atomic publication for private Overview artifacts."""
from __future__ import annotations

import ctypes
import datetime as dt
import hashlib
import json
import os
import re
import stat
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

import notion_alias_map as private

LIMIT = 1_000_000
STATE_LIMIT = 20_000
HEX = re.compile(r"[0-9a-f]{64}")


class BundleError(Exception):
    """Content-free error; callers must not use an unresolved bundle."""

    def __init__(self, message, *, stage=None, reason=None):
        super().__init__(message)
        self.stage = stage
        self.reason = reason


def _id(value):
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def _time(value):
    try:
        parsed = dt.datetime.fromisoformat(value)
    except (ValueError, TypeError):
        raise BundleError("Invalid bundle state") from None
    if parsed.tzinfo is None or parsed.utcoffset() != dt.timedelta(0):
        raise BundleError("Invalid bundle state")
    return parsed


def _encode(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _state(value):
    if (not isinstance(value, dict) or set(value) != {"schema_version", "last_success", "latest_attempt"}
            or type(value["schema_version"]) is not int or value["schema_version"] != 1):
        raise BundleError("Invalid bundle state")
    latest, success = value["latest_attempt"], value["last_success"]
    if latest is not None:
        if (not isinstance(latest, dict) or set(latest) != {"run_id", "status", "started_at", "finished_at"}
                or not _id(latest["run_id"]) or not isinstance(latest["status"], str)
                or latest["status"] not in {"running", "success", "failed", "interrupted"}):
            raise BundleError("Invalid bundle state")
        start = _time(latest["started_at"])
        if latest["status"] == "running":
            if latest["finished_at"] is not None:
                raise BundleError("Invalid bundle state")
        elif _time(latest["finished_at"]) < start:
            raise BundleError("Invalid bundle state")
    if success is not None:
        if (not isinstance(success, dict) or set(success) != {
                "run_id", "started_at", "finished_at", "payload_path", "payload_sha256",
                "receiver_policy_path", "receiver_policy_sha256", "consumer_manifest_path",
                "consumer_manifest_sha256", "evidence"}
                or not _id(success["run_id"])):
            raise BundleError("Invalid bundle state")
        run = success["run_id"]
        if (success["payload_path"] != f"{run}\\payload.json"
                or success["receiver_policy_path"] != f"{run}\\receiver-policy.json"
                or not isinstance(success["evidence"], dict)
                or not set(success["evidence"]).issubset({"grant", "confirmation", "observation"})
                or any(not isinstance(value, str) or not HEX.fullmatch(value)
                       for value in success["evidence"].values())
                or not ((success["consumer_manifest_path"], success["consumer_manifest_sha256"]) == (None, None)
                        or (success["consumer_manifest_path"] == f"{run}\\consumer-manifest.json"
                            and isinstance(success["consumer_manifest_sha256"], str)
                            and HEX.fullmatch(success["consumer_manifest_sha256"])))
                or any(not isinstance(success[key], str) or not HEX.fullmatch(success[key])
                       for key in ("payload_sha256", "receiver_policy_sha256"))
                or _time(success["finished_at"]) < _time(success["started_at"])):
            raise BundleError("Invalid bundle state")
        if latest is None or _time(success["finished_at"]) > _time(latest["started_at"]) and (
                latest["status"] != "success" or latest["run_id"] != run):
            raise BundleError("Invalid bundle state")
    if latest is not None and latest["status"] == "success":
        if (success is None or latest["run_id"] != success["run_id"]
                or latest["started_at"] != success["started_at"]
                or latest["finished_at"] != success["finished_at"]):
            raise BundleError("Invalid bundle state")
    return value


def _windows():
    if os.name != "nt":
        raise BundleError("Protected bundles require Windows")
    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    ptr = ctypes.c_void_p
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.LocalFree.argtypes = [ptr]
    kernel.LocalFree.restype = ptr
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ptr,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CreateDirectoryW.argtypes = [wintypes.LPCWSTR, ptr]
    kernel.CreateDirectoryW.restype = wintypes.BOOL
    kernel.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    kernel.MoveFileExW.restype = wintypes.BOOL
    advapi.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
    advapi.OpenProcessToken.restype = wintypes.BOOL
    advapi.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ptr, wintypes.DWORD,
                                           ctypes.POINTER(wintypes.DWORD)]
    advapi.GetTokenInformation.restype = wintypes.BOOL
    advapi.ConvertSidToStringSidW.argtypes = [ptr, ctypes.POINTER(wintypes.LPWSTR)]
    advapi.ConvertSidToStringSidW.restype = wintypes.BOOL
    advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ptr), ctypes.POINTER(wintypes.DWORD)]
    advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = wintypes.BOOL
    return kernel, advapi, wintypes, msvcrt


@contextmanager
def _security(*, inheritable=False):
    kernel, advapi, wintypes, _ = _windows()
    token = wintypes.HANDLE()
    sid_string = wintypes.LPWSTR()
    descriptor = ctypes.c_void_p()

    class Attributes(ctypes.Structure):
        _fields_ = [("length", wintypes.DWORD), ("descriptor", ctypes.c_void_p),
                    ("inherit", wintypes.BOOL)]

    try:
        if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 0x0008, ctypes.byref(token)):
            raise BundleError("Cannot establish private permissions")
        size = wintypes.DWORD()
        advapi.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))
        if not 0 < size.value <= 65536:
            raise BundleError("Cannot establish private permissions")
        data = ctypes.create_string_buffer(size.value)
        if not advapi.GetTokenInformation(token, 1, data, size.value, ctypes.byref(size)):
            raise BundleError("Cannot establish private permissions")
        sid = ctypes.cast(data, ctypes.POINTER(ctypes.c_void_p))[0]
        if not advapi.ConvertSidToStringSidW(sid, ctypes.byref(sid_string)):
            raise BundleError("Cannot establish private permissions")
        flags = "OICI" if inheritable else ""
        sddl = f"D:P(A;{flags};FA;;;{sid_string.value})"
        if not advapi.ConvertStringSecurityDescriptorToSecurityDescriptorW(
                sddl, 1, ctypes.byref(descriptor), None):
            raise BundleError("Cannot establish private permissions")
        attrs = Attributes(ctypes.sizeof(Attributes), descriptor, False)
        yield attrs
    finally:
        if descriptor.value:
            kernel.LocalFree(descriptor)
        if sid_string:
            kernel.LocalFree(ctypes.cast(sid_string, ctypes.c_void_p))
        if token.value:
            kernel.CloseHandle(token)


def _open_handle(path, *, directory=False, create=False, share=0x3, write_dac=False, lock=False):
    kernel, _, _, msvcrt = _windows()
    flags = 0x00200000 | (0x02000000 if directory else 0)
    access = (0x80000000 | (0x40000000 if create or write_dac else 0)
              | (0x00040000 if write_dac else 0))
    handle = None
    try:
        if create:
            with _security() as attrs:
                handle = kernel.CreateFileW(str(path), access, share, ctypes.byref(attrs), 1, flags, None)
        else:
            handle = kernel.CreateFileW(str(path), access, share, None, 3, flags, None)
        if handle == ctypes.c_void_p(-1).value:
            handle = None
            error = ctypes.get_last_error()
            busy = lock and error in (32, 33)
            raise BundleError("Cannot open protected bundle",
                              stage="lock" if lock else None,
                              reason="lock-busy" if busy else None)
        fd = msvcrt.open_osfhandle(handle, os.O_BINARY | (os.O_RDWR if create or write_dac else os.O_RDONLY))
        handle = None
        return fd
    except OSError:
        raise BundleError("Cannot open protected bundle") from None
    finally:
        if handle is not None:
            kernel.CloseHandle(handle)


def _verify_fd(fd, path, *, directory=False, verify_permissions=True):
    try:
        info = os.stat(path, follow_symlinks=False)
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise BundleError("Reparse points are not permitted")
        if directory != stat.S_ISDIR(info.st_mode):
            raise BundleError("Invalid protected bundle path")
        if not directory and (not stat.S_ISREG(info.st_mode) or os.fstat(fd).st_nlink != 1):
            raise BundleError("Invalid protected bundle path")
        if os.path.normcase(str(private._final_path(fd))) != os.path.normcase(os.path.realpath(path)):
            raise BundleError("Invalid protected bundle path")
        if verify_permissions:
            private._windows_private_handle(fd)
    except (OSError, private.AliasMapError):
        raise BundleError("Cannot verify protected bundle") from None


def _repair_private_dacl(fd):
    """Apply the current user's protected DACL to an already-owned lock handle."""
    kernel, advapi, wintypes, msvcrt = _windows()
    pointer = ctypes.c_void_p
    advapi.GetSecurityDescriptorDacl.argtypes = [
        pointer, ctypes.POINTER(wintypes.BOOL), ctypes.POINTER(pointer),
        ctypes.POINTER(wintypes.BOOL)]
    advapi.GetSecurityDescriptorDacl.restype = wintypes.BOOL
    advapi.SetSecurityInfo.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, pointer, pointer, pointer, pointer]
    advapi.SetSecurityInfo.restype = wintypes.DWORD
    try:
        with _security() as attrs:
            descriptor = pointer(attrs.descriptor)
            present, dacl, defaulted = wintypes.BOOL(), pointer(), wintypes.BOOL()
            if not advapi.GetSecurityDescriptorDacl(
                    descriptor, ctypes.byref(present), ctypes.byref(dacl), ctypes.byref(defaulted)) or not present.value:
                raise BundleError("Cannot secure lock", stage="lock", reason="unsafe-permissions")
            result = advapi.SetSecurityInfo(
                msvcrt.get_osfhandle(fd), 1, 0x4 | 0x80000000,
                None, None, dacl, None)
            if result != 0:
                raise BundleError("Cannot secure lock", stage="lock", reason="unsafe-permissions")
    except BundleError:
        raise
    except (OSError, private.AliasMapError):
        raise BundleError("Cannot secure lock", stage="lock", reason="unsafe-permissions") from None


def _open_lock(path):
    """Open/create one exclusive lock; repair only an owned canonical empty sentinel."""
    created = False
    try:
        fd = _open_handle(path, create=True, share=0, lock=True)
        created = True
    except BundleError as create_error:
        if not os.path.lexists(path):
            raise create_error
        fd = _open_handle(path, share=0, write_dac=True, lock=True)

    try:
        _verify_fd(fd, path, verify_permissions=False)
        private._windows_private_handle(fd, require_private=False)
        info = os.fstat(fd)
        if info.st_size not in (0, 1):
            raise BundleError("Invalid lock file", stage="lock", reason="unsafe-permissions")
        if info.st_size == 1:
            os.lseek(fd, 0, os.SEEK_SET)
            if os.read(fd, 2) != b"\0":
                raise BundleError("Invalid lock file", stage="lock", reason="unsafe-permissions")

        if created:
            private._windows_private_handle(fd)
        else:
            try:
                private._windows_private_handle(fd)
            except private.AliasMapError:
                _repair_private_dacl(fd)
                private._windows_private_handle(fd)

        if info.st_size == 0:
            os.lseek(fd, 0, os.SEEK_SET)
            if os.write(fd, b"\0") != 1:
                raise BundleError("Cannot initialize lock file", stage="lock",
                                  reason="unsafe-permissions")
            os.fsync(fd)
        _verify_fd(fd, path)
        return fd
    except (OSError, private.AliasMapError):
        os.close(fd)
        raise BundleError("Cannot verify protected lock", stage="lock",
                          reason="unsafe-permissions") from None
    except BundleError:
        os.close(fd)
        raise


def _new_dir(path, *, inheritable=False):
    kernel, _, _, _ = _windows()
    with _security(inheritable=inheritable) as attrs:
        if not kernel.CreateDirectoryW(str(path), ctypes.byref(attrs)):
            raise BundleError("Cannot create protected bundle directory")
    fd = _open_handle(path, directory=True)
    try:
        _verify_fd(fd, path, directory=True)
    finally:
        os.close(fd)


def _move(source, destination, *, replace):
    kernel, _, _, _ = _windows()
    for delay in (0.02, 0.05, 0.1, 0.2, None):
        if kernel.MoveFileExW(str(source), str(destination), 0x8 | (0x1 if replace else 0)):
            return
        error = ctypes.get_last_error()
        if error not in (5, 32) or delay is None:
            raise BundleError(f"Cannot commit protected bundle (Windows error {error})")
        time.sleep(delay)


def _write_new(path, data):
    fd = _open_handle(path, create=True)
    try:
        _verify_fd(fd, path)
        with os.fdopen(fd, "wb", closefd=False) as handle:
            handle.write(data)
            handle.flush()
            os.fsync(fd)
    except OSError:
        raise BundleError("Cannot write protected bundle") from None
    finally:
        os.close(fd)
    if _read(path, len(data)) != data:
        raise BundleError("Cannot verify protected bundle")


def _read(path, limit):
    fd = _open_handle(path)
    try:
        _verify_fd(fd, path)
        with os.fdopen(fd, "rb", closefd=False) as handle:
            data = handle.read(limit + 1)
        if len(data) > limit:
            raise BundleError("Protected bundle exceeds size limit")
        return data
    except OSError:
        raise BundleError("Cannot read protected bundle") from None
    finally:
        os.close(fd)


class BundleStore:
    """Lock a private root, publish immutable pairs, and resolve the committed pair."""

    def __init__(self, root, *, checkpoint=lambda _: None):
        self.root = root
        self.checkpoint = checkpoint
        self.handles = []
        self.lock_fd = None
        self.failure_stage = "private-root"

    def __enter__(self):
        _windows()
        if (not isinstance(self.root, Path) or not self.root.is_absolute()
                or str(self.root).startswith("\\\\") or os.path.normpath(str(self.root)) != str(self.root)
                or not private._outside_repositories(self.root)
                or os.path.lexists(self.root / ".git")):
            raise BundleError("Invalid private root", stage="private-root", reason="unsafe-permissions")
        try:
            # Keep each component open without delete sharing while using the root.
            for path in reversed((self.root, *self.root.parents)):
                info = os.stat(path, follow_symlinks=False)
                if not stat.S_ISDIR(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                    raise BundleError("Reparse points are not permitted")
                fd = _open_handle(path, directory=True)
                self.handles.append(fd)
                if os.path.normcase(str(private._final_path(fd))) != os.path.normcase(os.path.realpath(path)):
                    raise BundleError("Invalid private root")
            _verify_fd(self.handles[-1], self.root, directory=True)
            self.failure_stage = "lock"
            lock = self.root / "lock"
            self.lock_fd = _open_lock(lock)
            import msvcrt
            try:
                msvcrt.locking(self.lock_fd, msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                reason = "lock-busy" if exc.errno in (11, 13, 36) else "unsafe-permissions"
                raise BundleError("Cannot acquire protected bundle lock",
                                  stage="lock", reason=reason) from None
            return self
        except (OSError, private.AliasMapError, BundleError) as exc:
            stage = self.failure_stage
            self.__exit__(None, None, None)
            reason = exc.reason if isinstance(exc, BundleError) else None
            if reason not in {"lock-busy", "unsafe-permissions"}:
                reason = "unsafe-permissions"
            raise BundleError("Cannot lock protected bundle", stage=stage,
                              reason=reason) from None

    def __exit__(self, *_):
        if self.lock_fd is not None:
            os.close(self.lock_fd)
            self.lock_fd = None
        for fd in reversed(self.handles):
            os.close(fd)
        self.handles.clear()

    def _active(self):
        if self.lock_fd is None:
            raise BundleError("Protected bundle is not locked")

    def _manifest(self):
        path = self.root / "state.json"
        if not os.path.lexists(path):
            return {"schema_version": 1, "last_success": None, "latest_attempt": None}
        try:
            return _state(json.loads(_read(path, STATE_LIMIT), object_pairs_hook=private._unique_pairs))
        except (ValueError, UnicodeError, RecursionError, private.AliasMapError):
            raise BundleError("Invalid bundle state") from None

    def _save(self, value, stage):
        _state(value)
        data = _encode(value)
        if len(data) > STATE_LIMIT:
            raise BundleError("Invalid bundle state")
        temporary = self.root / (str(uuid.uuid4()) + ".tmp")
        self.checkpoint(stage + ":write")
        _write_new(temporary, data)
        target = self.root / "state.json"
        if os.path.lexists(target):
            _read(target, STATE_LIMIT)
        self.checkpoint(stage + ":swap")
        _move(temporary, target, replace=True)

    def resolve(self):
        self._active()
        value = self._manifest()
        success = value["last_success"]
        if success is None:
            return value, None
        folder = self.root / success["run_id"]
        fd = _open_handle(folder, directory=True)
        try:
            _verify_fd(fd, folder, directory=True)
            payload = _read(folder / "payload.json", LIMIT)
            policy = _read(folder / "receiver-policy.json", LIMIT)
            if success["consumer_manifest_path"] is not None:
                manifest = _read(folder / "consumer-manifest.json", LIMIT)
                if hashlib.sha256(manifest).hexdigest() != success["consumer_manifest_sha256"]:
                    raise BundleError("Protected bundle digest mismatch")
            for name, digest in success["evidence"].items():
                if hashlib.sha256(_read(folder / (name + ".json"), LIMIT)).hexdigest() != digest:
                    raise BundleError("Protected bundle digest mismatch")
        finally:
            os.close(fd)
        if (hashlib.sha256(payload).hexdigest() != success["payload_sha256"]
                or hashlib.sha256(policy).hexdigest() != success["receiver_policy_sha256"]):
            raise BundleError("Protected bundle digest mismatch")
        return value, (payload, policy)

    def last_evidence(self):
        value, pair = self.resolve()
        if pair is None:
            return {}
        success = value["last_success"]
        folder = self.root / success["run_id"]
        fd = _open_handle(folder, directory=True)
        try:
            _verify_fd(fd, folder, directory=True)
            result = {}
            for name, digest in success["evidence"].items():
                data = _read(folder / (name + ".json"), LIMIT)
                if hashlib.sha256(data).hexdigest() != digest:
                    raise BundleError("Protected bundle digest mismatch")
                result[name] = data
            return result
        finally:
            os.close(fd)

    def mark_interrupted(self, finished_at):
        """Mark a previously running attempt interrupted without changing its last success."""
        value, _ = self.resolve()
        attempt = value["latest_attempt"]
        if attempt is None or attempt["status"] != "running":
            return False
        if _time(finished_at) < _time(attempt["started_at"]):
            raise BundleError("Invalid attempt time")
        self._save({**value, "latest_attempt": {
            **attempt, "status": "interrupted", "finished_at": finished_at}}, "interrupted")
        return True

    def attempt(self, *, clock):
        self._active()
        return BundleAttempt(self, clock)

    def publish(self, payload, policy, *, clock):
        with self.attempt(clock=clock) as attempt:
            return attempt.commit(payload, policy)


class BundleAttempt:
    """Keep one protected attempt open from before source access until commit."""

    def __init__(self, store, clock):
        self.store, self.clock = store, clock
        self.directory = None
        self.running = None
        self.committed = False
        self.evidence = {}

    def __enter__(self):
        store = self.store
        store._active()
        started = self.clock()
        _time(started)
        value, _ = store.resolve()
        previous = value["latest_attempt"]
        if previous is not None and _time(started) < _time(previous["finished_at"] or previous["started_at"]):
            raise BundleError("Invalid attempt time")
        run = str(uuid.uuid4())
        self.folder = store.root / run
        if os.path.lexists(self.folder):
            raise BundleError("Bundle run already exists")
        self.record = {"run_id": run, "status": "running", "started_at": started, "finished_at": None}
        self.running = {**value, "latest_attempt": self.record}
        store._save(self.running, "running")
        try:
            _new_dir(self.folder)
            self.directory = _open_handle(self.folder, directory=True)
            _verify_fd(self.directory, self.folder, directory=True)
        except (OSError, BundleError):
            self._fail()
            self._close()
            raise BundleError("Cannot start protected attempt") from None
        return self

    def _close(self):
        if self.directory is not None:
            os.close(self.directory)
            self.directory = None

    def _fail(self):
        try:
            finished = self.clock()
            if _time(finished) < _time(self.record["started_at"]):
                raise BundleError("Invalid attempt time")
            failure = {**self.running, "latest_attempt": {
                **self.record, "status": "failed", "finished_at": finished}}
            self.store._save(failure, "failure")
        except (OSError, BundleError, StopIteration):
            pass  # The durable running state retains the previous success.

    def __exit__(self, typ, value, traceback):
        try:
            if not self.committed and typ is not KeyboardInterrupt and typ is not SystemExit:
                self._fail()
        finally:
            self._close()

    def _write(self, label, name, data):
        if self.directory is None or self.committed or not isinstance(data, bytes) or len(data) > LIMIT:
            raise BundleError("Invalid bundle artifact")
        temporary = self.folder / (str(uuid.uuid4()) + ".tmp")
        self.store.checkpoint(label + ":write")
        _write_new(temporary, data)
        self.store.checkpoint(label + ":swap")
        _move(temporary, self.folder / name, replace=False)
        if _read(self.folder / name, LIMIT) != data:
            raise BundleError("Cannot verify protected bundle")

    def record_evidence(self, name, data):
        if name not in {"grant", "confirmation", "observation"} or name in self.evidence:
            raise BundleError("Invalid attempt evidence")
        self._write(name, name + ".json", data)
        self.evidence[name] = hashlib.sha256(data).hexdigest()

    def commit(self, payload, policy, *, manifest=None, precommit=None):
        self._write("payload", "payload.json", payload)
        self._write("policy", "receiver-policy.json", policy)
        if manifest is not None:
            self._write("manifest", "consumer-manifest.json", manifest)
        finished = self.clock()
        if _time(finished) < _time(self.record["started_at"]):
            raise BundleError("Invalid attempt time")
        if precommit is not None:
            precommit()
        run = self.record["run_id"]
        success = {"run_id": run, "started_at": self.record["started_at"], "finished_at": finished,
                   "payload_path": f"{run}\\payload.json", "payload_sha256": hashlib.sha256(payload).hexdigest(),
                   "receiver_policy_path": f"{run}\\receiver-policy.json",
                   "receiver_policy_sha256": hashlib.sha256(policy).hexdigest(),
                   "consumer_manifest_path": f"{run}\\consumer-manifest.json" if manifest is not None else None,
                   "consumer_manifest_sha256": hashlib.sha256(manifest).hexdigest() if manifest is not None else None,
                   "evidence": dict(self.evidence)}
        final = {"schema_version": 1, "last_success": success, "latest_attempt": {
            **self.record, "status": "success", "finished_at": finished}}
        self.store._save(final, "success")
        self.committed = True
        return success
