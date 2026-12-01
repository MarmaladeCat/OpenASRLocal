"""Audited portable builds for dependencies with optional native accelerators."""

import tarfile

from ..storage.offline_bundle import canonical, digest_file
from .environment_wheels import wheel

CRCMOD_SHA256 = "dc7051a0db5f2bd48665a990d3ec1cc305a466a77358ca4492826f41f283601e"


def crcmod_wheel(source, destination):
    """Package crcmod 1.7's unmodified upstream Python 3 fallback, without setup.py."""
    if digest_file(source) != CRCMOD_SHA256:
        raise ValueError("crcmod: portable build requires the vetted 1.7 source SHA256")
    files = {}
    with tarfile.open(source, "r:gz") as archive:
        def read(name):
            entry = archive.getmember("crcmod-1.7/" + name)
            if not entry.isfile() or entry.size > 1024 * 1024:
                raise ValueError("crcmod: invalid portable source member")
            return archive.extractfile(entry).read()

        for name in ("__init__.py", "crcmod.py", "_crcfunpy.py", "predefined.py", "test.py"):
            files["crcmod/" + name] = read("python3/crcmod/" + name)
        info = "crcmod-1.7.dist-info/"
        files[info + "LICENSE"] = read("LICENSE")
        files[info + "UPSTREAM_README"] = read("README")
        files[info + "openlocalasr-source.json"] = canonical({
            "source_sha256": CRCMOD_SHA256, "build": "upstream-python3-fallback-v1",
            "optional_extension": False,
        })
        metadata = read("PKG-INFO")
    return wheel(destination, "crcmod", "1.7", files, metadata=metadata)
