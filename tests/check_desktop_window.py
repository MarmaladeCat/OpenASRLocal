"""Exercise real WebKitGTK/WebView2 with a disposable keyed downloader."""

import asyncio
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import patch

from aiohttp.test_utils import TestServer

from openlocalasr.api.downloader import DownloadQueue, create_downloader_app
from openlocalasr.desktop_window import open_window, window_command


async def check(root):
    key = secrets.token_urlsafe(32)
    app = create_downloader_app(DownloadQueue(root / "queue"), key, asyncio.Event())
    loaded = asyncio.Event()

    async def observe(request, response):
        if request.path == "/api/jobs" and response.status == 200:
            loaded.set()

    app.on_response_prepare.append(observe)
    children = []
    popen = subprocess.Popen

    def spawn(command, **options):
        assert key not in str(command)
        child = popen(command, **options)
        children.append(child)
        return child

    async with TestServer(app) as server:
        url = str(server.make_url("/?key=" + key))
        try:
            with patch.dict(os.environ, {"LOCALAPPDATA": str(root), "XDG_DATA_HOME": str(root),
                                         "XDG_CACHE_HOME": str(root / "cache"), "OPENASR_UI": ""}), \
                    patch("subprocess.Popen", spawn):
                window = []
                assert await asyncio.to_thread(open_window, url, "OpenLocalASR Test", None, window.append)
            await asyncio.wait_for(loaded.wait(), 30)
            start = asyncio.get_running_loop().time()
            window_command(window[0], "close")
            assert await asyncio.to_thread(window[0].wait, 6) == 0
            assert asyncio.get_running_loop().time() - start >= 1.95
            print("Native WebView loaded authenticated tasks and closed after the confirmation interval")
        finally:
            for child in children:
                if child.poll() is None:
                    child.terminate()
                await asyncio.to_thread(child.wait, 10)


if __name__ == "__main__":
    results = Path(__file__).resolve().parents[1] / "test-results"
    results.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=results, ignore_cleanup_errors=True) as directory:
        asyncio.run(check(Path(directory)))
