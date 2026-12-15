"""Bounded upload/import jobs; filesystem hashing stays outside the event loop."""

import asyncio
import os
import stat
import tempfile
import uuid
from pathlib import Path

from ..storage.offline_bundle import MAX_UPLOAD, BundleStore
from .environments import Environments


class OfflineImports:
    def __init__(self, root, downloads, environments=None):
        self.store = BundleStore(root, downloads)
        self.environments = environments or Environments(Path(root).parent / "runtimes")
        self.importing = False
        self.jobs = {}
        self.tasks = set()
        self.uploading = False

    def describe(self):
        return {"environments": self.store.describe(), "jobs": list(self.jobs.values()),
                "max_upload_bytes": MAX_UPLOAD}

    async def upload(self, request):
        if self.uploading or self.tasks or self.importing:
            raise RuntimeError("another bundle upload/import is running")
        if request.content_type not in {"application/zip", "application/x-bzip2", "application/octet-stream"}:
            raise ValueError("upload a ZIP or tar.bz2 package")
        if request.content_length is not None and request.content_length > MAX_UPLOAD:
            raise ValueError("offline package exceeds upload limit")
        self.uploading = True
        path = None
        try:
            self.store.root.mkdir(parents=True, exist_ok=True)
            descriptor, name = tempfile.mkstemp(prefix=".upload-", suffix=".zip", dir=self.store.root)
            path = Path(name)
            size = 0
            with os.fdopen(descriptor, "wb") as stream:
                async def receive():
                    nonlocal size
                    async for chunk in request.content.iter_chunked(1024 * 1024):
                        size += len(chunk)
                        if size > MAX_UPLOAD:
                            raise ValueError("offline package exceeds upload limit")
                        # Wait for each disk write before requesting more input (bounded memory).
                        stream.write(chunk)
                await asyncio.wait_for(receive(), 3600)
            identifier = uuid.uuid4().hex
            job = {"id": identifier, "status": "verifying", "error": "", "bytes": size}
            self.jobs[identifier] = job
            while len(self.jobs) > 20:
                self.jobs.pop(next(iter(self.jobs)))
            task = asyncio.create_task(self._import(path, job))
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
            path = None
            return job
        finally:
            self.uploading = False
            if path:
                path.unlink(missing_ok=True)

    def start_local(self, path):
        if self.uploading or self.tasks or self.importing:
            raise RuntimeError("another bundle upload/import is running")
        path = Path(path)
        identifier = uuid.uuid4().hex
        job = {"id": identifier, "status": "verifying", "error": "", "bytes": path.stat().st_size}
        self.jobs[identifier] = job
        while len(self.jobs) > 20:
            self.jobs.pop(next(iter(self.jobs)))
        task = asyncio.create_task(self._import(path, job, remove=False))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return job

    async def import_path(self, value):
        """Snapshot an administrator-selected backend file, never extract in place."""
        if not isinstance(value, str) or not value or "\0" in value or not Path(value).is_absolute():
            raise ValueError("Enter a complete absolute backend package file path.")
        if not value.lower().endswith((".zip", ".tar.bz2")):
            raise ValueError("Select a .zip or .tar.bz2 package file.")
        if ".." in Path(value).parts:
            raise ValueError("Parent traversal is not allowed in package paths.")
        if self.uploading or self.tasks or self.importing:
            raise RuntimeError("another bundle upload/import is running")
        self.uploading = True
        path = None
        # Shield the copy: cancellation must not release the single-import slot
        # or unlink its temporary file while the filesystem worker still owns it.
        copy = asyncio.create_task(asyncio.to_thread(self._snapshot_path, Path(value)))
        try:
            try:
                path = await asyncio.shield(copy)
            except asyncio.CancelledError:
                path = await copy
                raise
            self.uploading = False
            job = self.start_local(path)
            # start_local is also used for queue-owned exports, which it retains.
            # This private snapshot instead belongs to the import operation.
            task = next(iter(self.tasks))
            task.add_done_callback(lambda _: path.unlink(missing_ok=True))
            return job
        except BaseException:
            if path:
                path.unlink(missing_ok=True)
            raise
        finally:
            self.uploading = False

    def _snapshot_path(self, path):
        descriptor = None
        temporary = None
        try:
            if os.name == "posix":
                # Walk directories by descriptor so rename/symlink races cannot
                # redirect a checked ancestor to a different filesystem tree.
                directory_flags = getattr(os, "O_PATH", os.O_RDONLY) | os.O_DIRECTORY | os.O_NOFOLLOW
                parent = os.open(path.anchor, directory_flags)
                try:
                    for part in path.parts[1:-1]:
                        if part == "..":
                            raise ValueError("Parent traversal is not allowed in package paths.")
                        child = os.open(part, directory_flags, dir_fd=parent)
                        os.close(parent)
                        parent = child
                    descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
                finally:
                    os.close(parent)
            else:
                descriptor = self._open_windows(path)
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Package path must identify a regular file.")
            if not 0 < info.st_size <= MAX_UPLOAD:
                raise ValueError("Package is empty or exceeds the 32 GiB limit.")
            self.store.root.mkdir(parents=True, exist_ok=True)
            target, name = tempfile.mkstemp(prefix=".path-import-", suffix=".zip", dir=self.store.root)
            temporary = Path(name)
            with os.fdopen(target, "wb") as output:
                size = 0
                while chunk := os.read(descriptor, 1024 * 1024):
                    size += len(chunk)
                    if size > MAX_UPLOAD:
                        raise ValueError("Package exceeds the 32 GiB limit.")
                    output.write(chunk)
            after = os.fstat(descriptor)
            if (size, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != (
                    info.st_size, info.st_size, info.st_mtime_ns, info.st_ctime_ns):
                raise ValueError("Package changed while copying; choose a stable file.")
            result, temporary = temporary, None
            return result
        except FileNotFoundError:
            raise ValueError("Backend package file or parent directory does not exist.") from None
        except PermissionError:
            raise ValueError("The service process cannot read this package path.") from None
        except OSError:
            raise ValueError("Cannot read package: use a regular file, readable directories and no symbolic links.") from None
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if temporary:
                temporary.unlink(missing_ok=True)

    @staticmethod
    def _open_windows(path):
        """Pin ancestors against rename, open no-reparse, deny writes to source."""
        import ctypes
        import msvcrt
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                     wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                       wintypes.LPVOID, wintypes.DWORD]
        class Attributes(ctypes.Structure):
            _fields_ = [("attributes", wintypes.DWORD), ("tag", wintypes.DWORD)]
        handles = []
        try:
            for part in (*reversed(path.parents), path):
                final = part == path
                handle = kernel.CreateFileW(str(part), 0x80000000 if final else 0x80,
                                            1 if final else 3, None, 3, 0x02200000, None)
                if handle == ctypes.c_void_p(-1).value:
                    raise ctypes.WinError(ctypes.get_last_error())
                handles.append(handle)
                info = Attributes()
                if not kernel.GetFileInformationByHandleEx(handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
                    raise ctypes.WinError(ctypes.get_last_error())
                if info.attributes & 0x400:
                    raise ValueError("Package paths must not contain symbolic links or reparse points.")
            descriptor = msvcrt.open_osfhandle(handles[-1], os.O_RDONLY | os.O_BINARY)
            handles.pop()  # Descriptor now owns the non-writable, non-deletable file handle.
            return descriptor
        finally:
            for handle in reversed(handles):
                kernel.CloseHandle(handle)

    async def install_archive(self, path, on_manifest=None):
        if self.importing or self.uploading:
            raise RuntimeError("another bundle upload/import is running")
        self.importing = True
        publication = asyncio.create_task(asyncio.to_thread(self.store.import_bundle, path, on_manifest))
        try:
            try:
                result = await asyncio.shield(publication)
            except asyncio.CancelledError:
                await publication
                raise
            result["runtimes"] = []
            for entry in result["environments"]:
                if "model" not in entry:
                    continue
                job = await self.environments.start_bundle(self.store, entry["name"])
                checked = await self.environments.wait_ready(job)
                result["runtimes"].append({**checked, "model": entry["model"], "device": entry["device"]})
            return result
        finally:
            self.importing = False

    async def _import(self, path, job, *, remove=True):
        try:
            result = await self.install_archive(path, lambda manifest: job.update(
                models=[item["id"] for item in manifest["models"]], status="importing"))
            job.update(status="ready", result=result)
        except Exception as error:
            job.update(status="error", error=str(error) if isinstance(error, (ValueError, RuntimeError))
                       else "Import failed; check disk space and permissions. Existing content was retained.")
        finally:
            if remove:
                path.unlink(missing_ok=True)

    async def close(self):
        # Let transactional filesystem work finish before shutting down.
        await asyncio.gather(*self.tasks, return_exceptions=True)
