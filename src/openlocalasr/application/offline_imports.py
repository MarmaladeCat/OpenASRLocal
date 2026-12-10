"""Bounded upload/import jobs; filesystem hashing stays outside the event loop."""

import asyncio
import os
import tempfile
import uuid
from pathlib import Path

from ..storage.offline_bundle import MAX_UPLOAD, BundleStore


class OfflineImports:
    def __init__(self, root, downloads):
        self.store = BundleStore(root, downloads)
        self.jobs = {}
        self.tasks = set()
        self.uploading = False

    def describe(self):
        return {"environments": self.store.describe(), "jobs": list(self.jobs.values()),
                "max_upload_bytes": MAX_UPLOAD}

    async def upload(self, request):
        if self.uploading or self.tasks:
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
        if self.uploading or self.tasks:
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

    async def _import(self, path, job, *, remove=True):
        try:
            result = await asyncio.to_thread(self.store.import_bundle, path,
                                            lambda manifest: job.update(
                                                models=[item["id"] for item in manifest["models"]],
                                                status="importing"))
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
