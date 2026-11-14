"""Prepare this product's private data root; migrate only a stopped service's files."""

import argparse
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..foundation.paths import data_directory


def windows_access(directory, owner):
    identity = owner or subprocess.check_output(
        ["whoami.exe", "/user", "/fo", "csv", "/nh"], text=True
    )
    sid = re.search(r"S-1-\d+(?:-\d+)+", identity)
    if not sid:
        raise ValueError("A Windows SID is required")
    subprocess.run(["icacls.exe", str(directory), "/inheritance:r", "/grant:r",
                    "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F",
                    "*" + sid.group() + ":(OI)(CI)F"], check=True)


def prepare(directory, source=None, owner=None):
    directory = Path(directory).absolute()
    for parent in (directory, *directory.parents):
        if parent.is_symlink():
            raise ValueError("Data parents must not be symlinks")
    directory.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
    if source is not None and not directory.exists():
        source = Path(source).absolute()
        if source.is_symlink() or any(p.is_symlink() for p in source.rglob("*")):
            raise ValueError("Legacy data must not contain symlinks")
        with tempfile.TemporaryDirectory(prefix=".localasr-migrate-", dir=directory.parent) as temp:
            if os.name == "nt":
                windows_access(temp, owner)
            staged = Path(temp) / "data"
            shutil.copytree(source, staged)
            staged.chmod(0o700)
            staged.rename(directory)
    directory.mkdir(exist_ok=True, mode=0o700)
    if os.name == "nt":
        windows_access(directory, owner)
    elif owner is not None:
        import pwd

        user = pwd.getpwuid(int(owner)) if owner.isdigit() else pwd.getpwnam(owner)
        for entry in (directory, *directory.rglob("*")):
            if entry.is_symlink():
                raise ValueError("Data must not contain symlinks")
            os.chown(entry, user.pw_uid, user.pw_gid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="old complete data root; stop LocalASR first")
    parser.add_argument("--owner", default=os.environ.get("SUDO_UID"), help="Linux user/UID or Windows SID")
    args = parser.parse_args()
    prepare(data_directory(), args.source, args.owner)


if __name__ == "__main__":
    main()
