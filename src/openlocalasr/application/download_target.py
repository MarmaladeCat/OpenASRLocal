"""Explicit release targets, independent of the downloader host."""

from ..storage.offline_bundle import target_platform

TARGETS = {
    "linux-amd64": ("linux", "x86_64"),
    "linux-arm64": ("linux", "aarch64"),
    "windows-amd64": ("win32", "x86_64"),
}


def download_target(value=None):
    if value is None:
        return target_platform()  # Compatibility for standalone CLI callers.
    if isinstance(value, str) and value in TARGETS:
        system, arch = TARGETS[value]
        return {"os": system, "arch": arch, "python": "3.12", "implementation": "cpython",
                "libc": ["glibc", "2.36"] if system == "linux" else ["", ""]}
    if isinstance(value, dict) and any(value == download_target(key) for key in TARGETS):
        return dict(value)
    raise ValueError("select a supported target: Windows amd64, Linux amd64 or Linux arm64")


def target_tags(target):
    from pip._vendor.packaging.tags import compatible_tags, cpython_tags
    if target["os"] == "win32":
        platforms = ["win_amd64"]
    else:
        arch = target["arch"]
        platforms = []
        for minor in range(36, 16, -1):
            platforms.append(f"manylinux_2_{minor}_{arch}")
            if minor == 17:
                platforms.append("manylinux2014_" + arch)
        if arch == "x86_64":
            platforms.extend(["manylinux2010_x86_64", "manylinux1_x86_64"])
        platforms.append("linux_" + arch)
    return [*cpython_tags((3, 12), ["cp312"], platforms),
            *compatible_tags((3, 12), "cp312", platforms)]


def target_markers(target):
    windows = target["os"] == "win32"
    return {"implementation_name": "cpython", "implementation_version": "3.12.10",
            "os_name": "nt" if windows else "posix",
            "platform_machine": "AMD64" if windows else target["arch"],
            "platform_release": "", "platform_system": "Windows" if windows else "Linux",
            "platform_version": "", "python_full_version": "3.12.10",
            "platform_python_implementation": "CPython", "python_version": "3.12",
            "sys_platform": target["os"]}


def network_environment(environment, settings):
    result = dict(environment)
    mode = settings.get("connection", "proxy" if settings.get("proxy") else "environment")
    if mode != "environment":
        result = {k: v for k, v in result.items()
                  if k.lower() not in {"http_proxy", "https_proxy", "all_proxy", "no_proxy"}}
    if mode == "proxy":
        result.update(HTTP_PROXY=settings["proxy"], HTTPS_PROXY=settings["proxy"],
                      http_proxy=settings["proxy"], https_proxy=settings["proxy"],
                      NO_PROXY="", no_proxy="")
    return result
