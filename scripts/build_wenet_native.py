"""Build pinned WeNet data wheels in isolated Windows or Linux environments."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REVISION = "d17059667d6afe0680d19b3a4948ab825ef25105"
WETEXT = "039007e6b819bd40c4c4a0644f3939da1da47e44"
MSVC_VERSION = "14.44"
SOURCES = {
    "wenet": (f"https://codeload.github.com/wenet-e2e/wenet/tar.gz/{REVISION}",
              "b328889e72b78db2f33b5882b54b44af4a5665c09fcc881c5b734a0167df43ec", "wenet.tar.gz"),
    "libtorch": ("https://download.pytorch.org/libtorch/cpu/libtorch-win-shared-with-deps-2.2.0%2Bcpu.zip",
                 "96bc833184a7c13a088a2a83cab5a2be853c0c9d9f972740a50580173d0c796d", "libtorch-windows.zip"),
    "gflags": ("https://github.com/gflags/gflags/archive/v2.2.2.zip",
               "19713a36c9f32b33df59d1c79b4958434cb005b5b47dc5400a7a4b078111d9b5", "gflags-2.2.2.zip"),
    "glog": ("https://github.com/google/glog/archive/v0.4.0.zip",
             "9e1b54eb2782f53cd8af107ecf08d2ab64b8d0dc2b7f5594472f3bd63ca85cdc", "glog-0.4.0.zip"),
    "openfst": ("https://github.com/kkm000/openfst/archive/refs/tags/win/1.7.2.1.tar.gz",
                "e04e1dabcecf3a687ace699ccb43a8a27da385777a56e69da6e103344cc66bca", "openfst-1.7.2.1.tar.gz"),
    "wetextprocessing": (f"https://codeload.github.com/wenet-e2e/WeTextProcessing/tar.gz/{WETEXT}",
                         "038a919f38378e63b1722554146de5f96164e09ad0ad7ffd2240ebbe53a3830c",
                         f"wetextprocessing-{WETEXT}.tar.gz"),
    "boost": ("https://archives.boost.io/release/1.75.0/source/boost_1_75_0.tar.gz",
              "aeb26f80e80945e82ee93e5939baebdca47b9dee80a07d3144be1e1a6a66dd6a", "boost.tar.gz"),
}


def checksum(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def fetch_sources(cache):
    sources = cache / "sources"
    archives = cache / "archives"
    archives.mkdir(parents=True, exist_ok=True)
    for name, (url, digest, filename) in SOURCES.items():
        archive = archives / filename
        if not archive.exists():
            print("Downloading", name, flush=True)
            temporary = archive.with_suffix(".part")
            with urlopen(url, timeout=120) as response, temporary.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            temporary.replace(archive)
        if checksum(archive) != digest:
            raise ValueError("source checksum mismatch: " + name)
        target = sources / name
        marker = target / ".source-sha256"
        if marker.is_file() and marker.read_text() == digest:
            continue
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        # All inputs are digest-pinned. Strip the archive's single root, and only
        # extract regular files; WeNet's core aliases are materialized below.
        if filename.endswith(".zip"):
            with zipfile.ZipFile(archive) as bundle:
                for member in bundle.infolist():
                    parts = Path(member.filename).parts[1:]
                    if parts and not member.is_dir():
                        destination = target.joinpath(*parts)
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with bundle.open(member) as src, destination.open("wb") as dst:
                            shutil.copyfileobj(src, dst)
        else:
            with tarfile.open(archive) as bundle:
                for member in bundle:
                    parts = Path(member.name).parts[1:]
                    if parts and member.isfile():
                        destination = target.joinpath(*parts)
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with bundle.extractfile(member) as src, destination.open("wb") as dst:
                            shutil.copyfileobj(src, dst)
        marker.write_text(digest)
    return sources


def portable_tools(cache):
    """Extract a fixed compiler/SDK into the build cache without a system install."""
    tools = cache / "tools"
    tools.mkdir(parents=True, exist_ok=True)
    script = tools / "vsdownload.py"
    if not script.exists():
        url = ("https://raw.githubusercontent.com/mstorsjo/msvc-wine/"
               "5dd115047b7ddcbb53cbc8b5b14163a20f4334fe/vsdownload.py")
        with urlopen(url, timeout=60) as response:
            script.write_bytes(response.read())
    if checksum(script) != "7b64ac2557a51df6ef8c7670d9cc92abe97509c8d689f3e0e8bb535fcc10e300":
        raise ValueError("compiler extraction helper checksum mismatch")
    compiler = tools / "msvc"
    marker = compiler / "prepared.json"
    if not marker.exists() or json.loads(marker.read_text())["msvc"] != MSVC_VERSION:
        sys.path.insert(0, str(tools))
        import vsdownload
        arguments = vsdownload.getArgsParser().parse_args([
            "--major", "17", "--msvc-version", MSVC_VERSION, "--sdk-version", "10.0.22621",
            "--architecture", "x64", "--host-arch", "x64", "--with-default", "no",
            "--with-msvc", "yes", "--with-sdk", "yes", "--with-asan", "no", "--with-atl", "no",
            "--skip-recommended", "--accept-license",
        ])
        manifest_path = tools / "manifest.json"
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text())
        else:
            manifest = vsdownload.getManifest(arguments)
            manifest_path.write_text(json.dumps(manifest))
        packages = vsdownload.getPackages(manifest, "x64", "en")
        vsdownload.setPackageSelection(arguments, packages)
        vsdownload.lowercaseIgnores(arguments)
        selected = vsdownload.getSelectedPackages(packages, arguments)
        # Certification kits and app deployment tools are unrelated to building
        # this desktop binary and have different administrative-install rules.
        sdk_msi = {
            "Universal CRT Headers Libraries and Sources-x86_en-us.msi",
            "Windows SDK Desktop Headers x64-x86_en-us.msi",
            "Windows SDK Desktop Headers x86-x86_en-us.msi",
            "Windows SDK Desktop Libs x64-x86_en-us.msi",
            "Windows SDK Desktop Tools x64-x86_en-us.msi",
            "Windows SDK for Windows Store Apps Headers-x86_en-us.msi",
            "Windows SDK for Windows Store Apps Libs-x86_en-us.msi",
            "Windows SDK for Windows Store Apps Tools-x86_en-us.msi",
        }
        for package in selected:
            if package["id"].startswith(("Win10SDK", "Win11SDK")):
                package["payloads"] = [item for item in package["payloads"]
                                       if not item["fileName"].endswith(".msi")
                                       or vsdownload.getPayloadName(item) in sdk_msi]
        vsdownload.downloadPackages(selected, str(tools / "downloads"))
        unpack = compiler / "unpack"
        vsdownload.extractPackages(selected, str(tools / "downloads"), str(unpack))
        vsdownload.moveVCSDK(str(unpack), str(compiler))
        shutil.rmtree(unpack)
        marker.write_text(json.dumps({"msvc": MSVC_VERSION, "sdk": "10.0.22621"}))
    python = tools / "python/Scripts/python.exe"
    if not python.exists():
        subprocess.run([sys.executable, "-m", "venv", str(tools / "python")], check=True)
    cmake = tools / "python/Scripts/cmake.exe"
    if not cmake.exists():
        subprocess.run([str(python), "-m", "pip", "install", "cmake==3.28.4", "ninja==1.11.1.3"],
                       check=True)
    vc = next((compiler / "VC/Tools/MSVC").glob(MSVC_VERSION + ".*"))
    sdk = compiler / "Windows Kits/10"
    version = next((sdk / "Include").glob("10.0.22621.*")).name
    os.environ["PATH"] = os.pathsep.join([
        str(vc / "bin/Hostx64/x64"), str(sdk / "bin" / version / "x64"),
        str(tools / "python/Scripts"), os.environ["PATH"]])
    os.environ["INCLUDE"] = os.pathsep.join(map(str, [
        vc / "include", *(sdk / "Include" / version / name for name in ("ucrt", "shared", "um", "winrt"))]))
    os.environ["LIB"] = os.pathsep.join(map(str, [
        vc / "lib/x64", *(sdk / "Lib" / version / name / "x64" for name in ("ucrt", "um"))]))
    return cmake, ["-G", "Ninja"]


def build(cache, output, jobs, prepare_tools=False):
    if sys.platform != "win32":
        raise ValueError("run this Windows build in the isolated Windows x64 build environment")
    vswhere = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / (
        "Microsoft Visual Studio/Installer/vswhere.exe")
    if prepare_tools:
        cmake, generator = portable_tools(cache)
    elif not vswhere.is_file():
        raise ValueError("MSVC Build Tools with Desktop development with C++ are required")
    else:
        installation = subprocess.check_output([
            str(vswhere), "-latest", "-products", "*", "-requires",
            "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath",
        ], text=True).strip()
        if not installation:
            raise ValueError("MSVC x64 compiler and Windows SDK are required")
        cmake = Path(installation) / "Common7/IDE/CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe"
        generator = ["-A", "x64"]
    if not cmake.is_file():
        raise ValueError("install the MSVC CMake component in the isolated build environment")
    sources = fetch_sources(cache)
    source = sources / "wenet"
    core = source / "runtime/core"
    runtime = source / "runtime/libtorch"
    build_file = runtime / "CMakeLists.txt"
    build_file.write_text(build_file.read_text().replace(
        'get_filename_component(fc_base "fc_base" REALPATH BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")',
        'set(fc_base "${CMAKE_BINARY_DIR}/fc_base")'))
    for path in core.iterdir():
        if path.is_dir():
            shutil.copytree(path, runtime / path.name, dirs_exist_ok=True)
    text_build = runtime / "cmake/wetextprocessing.cmake"
    text_build.write_text(text_build.read_text().replace(
        "add_subdirectory(${wetextprocessing_SOURCE_DIR}/runtime/utils)",
        "add_subdirectory(${wetextprocessing_SOURCE_DIR}/runtime/utils ${CMAKE_BINARY_DIR}/wetext-utils)"
    ).replace(
        "add_subdirectory(${wetextprocessing_SOURCE_DIR}/runtime/processor)",
        "add_subdirectory(${wetextprocessing_SOURCE_DIR}/runtime/processor ${CMAKE_BINARY_DIR}/wetext-processor)"
    ))
    params = runtime / "decoder/params.h"
    params.write_text(params.read_text().replace("const int kNumGemmThreads = 1;",
                                               "const int kNumGemmThreads = FLAGS_core_number;"))
    websocket = runtime / "websocket/websocket_server.cc"
    websocket.write_text(websocket.read_text().replace('make_address("0.0.0.0")',
                                                     'make_address("127.0.0.1")'))
    shutil.copytree(runtime / "patch/openfst", sources / "openfst", dirs_exist_ok=True)
    wetext = sources / "wetextprocessing/runtime/processor/wetext_processor.cc"
    wetext.write_text(wetext.read_text().replace("StringCompiler<StdArc>>()",
                                               "StringCompiler<StdArc>>(fst::BYTE)").replace(
                                                   "StringPrinter<StdArc>>()",
                                                   "StringPrinter<StdArc>>(fst::BYTE)"))
    directory = cache / ("build-msvc" + MSVC_VERSION)
    command = [str(cmake), "-S", str(runtime), "-B", str(directory), *generator,
               "-DCMAKE_BUILD_TYPE=Release", "-DBUILD_TESTING=OFF", "-DBUILD_SHARED_LIBS=OFF",
               "-DCMAKE_CXX_STANDARD=17", "-DCMAKE_POLICY_VERSION_MINIMUM=3.5"]
    command += [f"-DFETCHCONTENT_SOURCE_DIR_{name.upper()}={sources / name}"
                for name in SOURCES if name != "wenet"]
    subprocess.run(command, check=True)
    result = subprocess.run([str(cmake), "--build", str(directory), "--config", "Release",
                             "--target", "websocket_server_main", "--parallel", str(jobs)])
    if result.returncode:
        # Some compiler crashes have no textual diagnostic. Capture the native
        # exit code of the failing translation unit rather than losing it to Ninja.
        if generator == ["-G", "Ninja"]:
            commands = subprocess.check_output(["ninja", "-t", "commands"], cwd=directory, text=True)
            for command in commands.splitlines():
                if "/TP " in command and " -c " in command and "wetext_processor.cc" in command:
                    probe = subprocess.run(command, shell=True, cwd=directory,
                                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    print("wetext compiler exit:", hex(probe.returncode & 0xffffffff),
                          probe.stdout.decode(errors="replace"), flush=True)
        raise ValueError("WeNet native compilation failed")
    binaries = list(directory.rglob("websocket_server_main.exe"))
    if len(binaries) != 1:
        raise ValueError("build did not produce exactly one native executable")
    payload = cache / "payload"
    if payload.exists():
        shutil.rmtree(payload)
    payload.mkdir()
    shutil.copy2(binaries[0], payload / binaries[0].name)
    library = payload / "lib"
    library.mkdir()
    for dll in (sources / "libtorch/lib").glob("*.dll"):
        shutil.copy2(dll, library / dll.name)
    redist = cache / "tools/msvc/VC/Redist/MSVC"
    if prepare_tools:
        for dll in redist.glob("*/x64/Microsoft.VC143.CRT/*.dll"):
            shutil.copy2(dll, library / dll.name)
    for dll in directory.rglob("*.dll"):
        if dll.name not in {p.name for p in library.iterdir()}:
            shutil.copy2(dll, library / dll.name)
    licenses = payload / "licenses"
    license_index = {}
    for dependency in SOURCES:
        for path in (sources / dependency).rglob("*"):
            if path.is_file() and path.name.lower().startswith(("license", "copying", "notice")):
                original = path.relative_to(sources / dependency).as_posix()
                short = hashlib.sha256(original.encode()).hexdigest()[:16]
                destination = licenses / (dependency + "-" + short + ".txt")
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, destination)
                license_index[destination.name] = {"dependency": dependency, "path": original,
                                                  "sha256": checksum(path)}
    (licenses / "index.json").write_text(json.dumps(license_index, indent=2))
    (payload / "provenance.json").write_text(json.dumps({
        "revision": REVISION, "source_sha256": SOURCES["wenet"][1],
        "platform": {"os": "win32", "arch": "x86_64"}, "binary": binaries[0].name,
        "libtorch": "2.2.0", "sources": {key: value[1] for key, value in SOURCES.items()},
    }, indent=2))
    env = {**os.environ, "PATH": str(library) + os.pathsep + os.environ["PATH"]}
    probe = subprocess.run([str(payload / binaries[0].name), "--help"], env=env,
                           capture_output=True, text=True, timeout=30)
    if probe.returncode not in (0, 1) or "core_number" not in probe.stdout + probe.stderr:
        raise ValueError("native executable cannot load: " + str(probe.returncode) + "\n" +
                         (probe.stdout + probe.stderr)[:5000])
    sys.path.insert(0, str(ROOT / "src"))
    from openlocalasr.entrypoints.environment_wheels import native_licenses, wheel
    native_licenses(cache, licenses)
    output.mkdir(parents=True, exist_ok=True)
    files = {"openlocalasr_wenet_native/__init__.py": b"# Pinned WeNet runtime.\n"}
    files.update({"openlocalasr_wenet_native/" + p.relative_to(payload).as_posix(): p
                  for p in payload.rglob("*") if p.is_file()})
    artifact = wheel(output, "openlocalasr_wenet_native", "0.0.0+" + REVISION[:12],
                     files, "py3-none-win_amd64")
    print(json.dumps({"artifact": str(artifact), "sha256": checksum(artifact),
                      "bytes": artifact.stat().st_size}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("windows", "linux"),
                        default="windows" if sys.platform == "win32" else "linux")
    parser.add_argument("--arch", choices=("amd64", "arm64"), default="amd64")
    parser.add_argument("--product-wheel", type=Path, help="Linux: matching wheel containing the pinned shell recipes")
    parser.add_argument("--inputs", type=Path, help="Linux: reuse previously downloaded, hash-checked source archives")
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--prepare-tools", action="store_true",
                        help="extract pinned MSVC/SDK tools into this isolated build cache")
    args = parser.parse_args()
    output = (args.output or ROOT / f".cache/build/artifacts/{args.platform}/{args.arch}/wenet-native").resolve()
    cache = (args.cache or ROOT / f".cache/build/wenet-{args.platform}-{args.arch}").resolve()
    if args.platform == "windows":
        if args.arch != "amd64":
            parser.error("the Windows build targets amd64")
        # Keep the existing isolated toolchain cache path.
        cache = (args.cache or ROOT / ".cache/build/wenet-windows").resolve()
        build(cache, output, args.jobs, args.prepare_tools)
    else:
        if not args.product_wheel:
            parser.error("--product-wheel is required for the Linux build")
        sys.path.insert(0, str(ROOT / "src"))
        from openlocalasr.entrypoints.environment_wheels import native_wheel
        output.mkdir(parents=True, exist_ok=True)
        artifact = native_wheel(output, args.product_wheel.resolve(), cache, inputs=args.inputs,
                                target={"os": "linux", "arch": "x86_64" if args.arch == "amd64" else "aarch64",
                                        "python": "3.12", "implementation": "cpython"})
        print(json.dumps({"artifact": str(artifact), "sha256": checksum(artifact),
                          "bytes": artifact.stat().st_size}), flush=True)
