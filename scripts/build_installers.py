"""Platform-owned service installers around the isolated native payload."""

import hashlib
import os
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UPGRADE = uuid.UUID("b142a487-d144-4d2d-929b-672e1d90da80")


def deb(payload, destination, version, arch, image):
    stage = payload.parent / "deb"
    if stage.exists():
        shutil.rmtree(stage)
    shutil.copytree(payload, stage / "opt/openlocalasr")
    control = stage / "DEBIAN"
    control.mkdir()
    (control / "control").write_text(
        f"Package: openlocalasr\nVersion: {version}\nArchitecture: {arch}\n"
        "Maintainer: OpenLocalASR maintainers\nSection: sound\nPriority: optional\n"
        "Depends: libc6 (>= 2.36), adduser, init-system-helpers\n"
        "Suggests: python3-gi, gir1.2-webkit2-4.1, xdg-utils\n"
        f"Installed-Size: {sum(p.stat().st_size for p in payload.rglob('*') if p.is_file()) // 1024}\n"
        "Description: OpenLocalASR HTTP/WS service with private Python\n"
        " Model weights and optional inference environments are managed separately.\n"
    )
    for name in ("postinst", "prerm", "postrm"):
        shutil.copy2(ROOT / "packaging/linux" / name, control / name)
        (control / name).chmod(0o755)
    for source, relative in (
        ("openlocalasr.service", "usr/lib/systemd/system/openlocalasr.service"),
        ("service.env", "etc/openlocalasr/service.env"),
    ):
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / "packaging/linux" / source, target)
    (control / "conffiles").write_text("/etc/openlocalasr/service.env\n")
    desktop = stage / "usr/share/applications/openlocalasr.desktop"
    desktop.parent.mkdir(parents=True, exist_ok=True)
    binary = stage / "usr/bin/openlocalasr"
    binary.parent.mkdir(parents=True, exist_ok=True)
    binary.write_text('#!/bin/sh\nexec /bin/sh /opt/openlocalasr/run.sh "$@"\n')
    binary.chmod(0o755)
    for mode, label in (("local", "本地"), ("remote", "远程")):
        entry = desktop if mode == "local" else desktop.with_name("openlocalasr-remote.desktop")
        entry.write_text(
            f"[Desktop Entry]\nType=Application\nName=OpenLocalASR 设置页面-{label}\n"
            f"Exec=/usr/bin/openlocalasr --settings-{mode}\n"
            "Terminal=false\nCategories=Utility;\n"
        )
    subprocess.run([
        "docker", "run", "--rm", "--platform", "linux/" + arch,
        "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
        "-v", f"{stage}:/stage:ro", "-v", f"{destination.parent}:/output",
        image, "dpkg-deb", "--root-owner-group", "-Zgzip", "--build",
        "/stage", "/output/" + destination.name,
    ], check=True)


def wix_source(payload, source, version):
    namespace = "http://schemas.microsoft.com/wix/2006/wi"
    ET.register_namespace("", namespace)

    def element(parent, tag, **attributes):
        return ET.SubElement(parent, "{" + namespace + "}" + tag, attributes)

    document = ET.Element("{" + namespace + "}Wix")
    product = element(document, "Product", Id="*", Name="OpenLocalASR", Language="2052", Codepage="936",
                      Version=version, Manufacturer="OpenLocalASR", UpgradeCode=str(UPGRADE))
    element(product, "Package", InstallerVersion="500", Compressed="yes",
            InstallScope="perMachine", InstallPrivileges="elevated", Platform="x64")
    element(product, "MediaTemplate", EmbedCab="yes")
    element(product, "MajorUpgrade", AllowSameVersionUpgrades="yes",
            Schedule="afterInstallInitialize", DowngradeErrorMessage="A newer OpenLocalASR is installed.")
    element(product, "Condition", Message="Windows x64 is required.").text = "Installed OR VersionNT64 >= 603"
    for property_name, registry_name in (("INSTALLDIR", "InstallDir"), ("DATADIR", "DataDir")):
        element(product, "Property", Id=property_name, Secure="yes")
        previous = "PREVIOUS" + property_name
        stored = element(product, "Property", Id=previous, Secure="yes")
        element(stored, "RegistrySearch", Id="Previous" + registry_name, Root="HKLM",
                Key="Software\\OpenLocalASR", Name=registry_name, Type="raw", Win64="yes")
        element(product, "SetProperty", Id=property_name, Value=f"[{previous}]",
                After="AppSearch", Sequence="both").text = f"NOT {property_name} AND {previous}"
    existing = element(product, "Property", Id="EXISTING_SERVICE")
    element(existing, "RegistrySearch", Id="ExistingService", Root="HKLM",
            Key="SYSTEM\\CurrentControlSet\\Services\\OpenLocalASR", Name="ImagePath", Type="raw", Win64="yes")
    target = element(product, "Directory", Id="TARGETDIR", Name="SourceDir")
    element(target, "Directory", Id="ProgramMenuFolder")
    install = element(element(target, "Directory", Id="ProgramFiles64Folder"),
                      "Directory", Id="INSTALLDIR", Name="OpenLocalASR")
    data = element(element(target, "Directory", Id="CommonAppDataFolder"),
                   "Directory", Id="DataRoot", Name="OpenASR")
    element(data, "Directory", Id="DATADIR", Name="localasr")
    feature = element(product, "Feature", Id="Service", Title="OpenLocalASR service",
                      Level="1", Absent="disallow", ConfigurableDirectory="INSTALLDIR")
    directories = {Path("."): install}
    ids = {}
    for path in sorted(payload.rglob("*")):
        relative = path.relative_to(payload)
        identity = hashlib.sha256(relative.as_posix().encode()).hexdigest()[:24]
        if path.is_dir():
            directories[relative] = element(directories[relative.parent], "Directory",
                                           Id="D" + identity, Name=path.name)
            continue
        component = element(directories[relative.parent], "Component", Id="C" + identity,
                            Guid=str(uuid.uuid5(UPGRADE, relative.as_posix())), Win64="yes")
        ids[relative.as_posix()] = "F" + identity
        file_node = element(component, "File", Id="F" + identity, Name=path.name,
                            Source=str(path.resolve()), KeyPath="yes")
        if relative.as_posix() == "python/pythonw.exe":
            for mode, label in (("local", "本地"), ("remote", "远程")):
                element(file_node, "Shortcut", Id="LocalASRDesktop" + mode,
                        Name="OpenLocalASR 设置页面-" + label,
                        Directory="ProgramMenuFolder", Advertise="yes", WorkingDirectory="INSTALLDIR",
                        Arguments="-B -m openlocalasr --settings-" + mode)
        element(feature, "ComponentRef", Id="C" + identity)
        if relative.as_posix() == "python/python.exe":
            element(component, "RegistryValue", Root="HKLM", Key="Software\\OpenLocalASR",
                    Name="InstallDir", Type="string", Value="[INSTALLDIR]")
            element(component, "RegistryValue", Root="HKLM", Key="Software\\OpenLocalASR",
                    Name="DataDir", Type="string", Value="[DATADIR]")
            element(component, "ServiceInstall", Id="InstallService", Name="OpenLocalASR",
                    DisplayName="OpenLocalASR", Description="Local ASR HTTP/WS and web administration",
                    Type="ownProcess", Start="auto", ErrorControl="normal", Vital="yes",
                    Arguments='-B -m openlocalasr.entrypoints.windows_service run --config "[DATADIR]host.json"')
            element(component, "ServiceControl", Id="ControlService", Name="OpenLocalASR",
                    Start="install", Stop="both", Remove="uninstall", Wait="yes")
    sequence = element(product, "InstallExecuteSequence")
    element(product, "CustomAction", Id="RefuseForeignService",
            Error="Unregister the existing manually installed OpenLocalASR service first. Data is retained.")
    element(sequence, "Custom", Action="RefuseForeignService", Before="InstallInitialize").text = (
        "NOT Installed AND NOT WIX_UPGRADE_DETECTED AND EXISTING_SERVICE"
    )
    element(product, "CustomAction", Id="PrepareState", FileKey=ids["python/python.exe"],
            ExeCommand=f'-B "[#{ids["prepare_state.py"]}]" "[DATADIR]."',
            Execute="deferred", Impersonate="no", Return="check")
    element(sequence, "Custom", Action="PrepareState", After="InstallFiles").text = 'NOT REMOVE~="ALL"'
    element(product, "UIRef", Id="WixUI_InstallDir")
    element(product, "Property", Id="WIXUI_INSTALLDIR", Value="INSTALLDIR")
    ui = element(product, "UI")
    for dialog, control, value in (
        ("WelcomeDlg", "Next", "InstallDirDlg"), ("InstallDirDlg", "Back", "WelcomeDlg"),
    ):
        element(ui, "Publish", Dialog=dialog, Control=control, Event="NewDialog",
                Value=value, Order="2").text = "NOT Installed"
    ET.ElementTree(document).write(source, encoding="utf-8", xml_declaration=True)


def msi(payload, destination, version, wix_bin=None):
    if os.name != "nt":
        raise RuntimeError("MSI must be built in the isolated Windows environment")
    shutil.copy2(ROOT / "packaging/windows/prepare_state.py", payload / "prepare_state.py")
    configured = wix_bin or os.environ.get("WIX")
    if configured:
        tools = Path(configured)
        if not (tools / "candle.exe").is_file():
            tools /= "bin"
    else:
        candle = shutil.which("candle.exe")
        if not candle:
            raise RuntimeError("WiX 3.14.1 is required: pass --wix-bin")
        tools = Path(candle).parent
    source = payload.parent / "service.wxs"
    obj = source.with_suffix(".wixobj")
    wix_source(payload, source, version)
    extensions = ["-ext", str(tools / "WixUIExtension.dll")]
    subprocess.run([str(tools / "candle.exe"), "-nologo", "-arch", "x64", *extensions,
                    "-out", str(obj), str(source)], check=True)
    # WiX UI localization also selects the MSI database code page for the Start menu names.
    subprocess.run([str(tools / "light.exe"), "-nologo", "-cultures:zh-cn", "-sice:ICE61", *extensions,
                    "-out", str(destination), str(obj)], check=True)
    symbols = destination.with_suffix(".wixpdb")
    if symbols.exists():
        symbols.replace(payload.parent / symbols.name)
