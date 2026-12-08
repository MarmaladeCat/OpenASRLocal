"""Exclusive downloader/task ownership and narrowly scoped transient cleanup."""

import os
import re
import shutil
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def work_lock(root, filename=".downloader.lock"):
    """Locks are released by the OS even when a downloader or worker is killed."""
    Path(root).mkdir(parents=True, exist_ok=True)
    with (Path(root) / filename).open("a+b") as stream:
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                if os.fstat(stream.fileno()).st_size == 0:
                    stream.write(b"0")
                    stream.flush()
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ValueError("another downloader owns this work directory") from error
        else:
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as error:
                raise ValueError("another downloader owns this work directory") from error
        try:
            yield
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def cleanup_task(root, identifier):
    """Remove only transient files of a known, inactive task; retain caches/exports."""
    if not isinstance(identifier, str) or not re.fullmatch(r"[0-9a-f]{32}", identifier):
        return False
    tasks = Path(root) / "tasks"
    directory = tasks / identifier
    if linked(tasks) or linked(directory):
        return False
    if not directory.is_dir():
        return True
    try:
        with work_lock(directory, ".worker.lock"):
            for path in directory.iterdir():
                if linked(path):
                    continue
                if path.name.startswith((".openlocalasr-download-", ".wheels-", ".package-")):
                    if path.is_dir():
                        shutil.rmtree(path)
                elif path.name.startswith(".bundle-") and path.is_file():
                    path.unlink()
        return True
    except (OSError, ValueError):
        # Busy workers/Windows handles are retried on the next owned startup.
        return False
