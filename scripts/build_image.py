"""Build and export the product's own Docker image with an offline deployment kit."""

import argparse
import json
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

from release import identity

ROOT = Path(__file__).resolve().parents[1]


def build(arch, network=None, engine="funasr", torch_index="cpu"):
    name, version = identity()
    engines = engine.split(",") if engine != "none" else []
    if set(engines) - {"funasr", "whisper", "sherpa", "qwen"}:
        raise ValueError("unknown engine extra")
    if torch_index != "cpu" and "sherpa" in engines:
        raise ValueError("the pinned sherpa runtime is CPU-only")
    flavor = "" if (engine, torch_index) == ("funasr", "cpu") else "-" + engine.replace(",", "-") + "-" + torch_index
    image = f"{name.lower()}:{version}-linux-{arch}{flavor}"
    command = [
        "docker",
        "build",
        "--platform",
        "linux/" + arch,
        "-f",
        "packaging/docker/Dockerfile",
        "-t",
        image,
        "--label",
        "org.opencontainers.image.version=" + version,
        "--build-arg", "ENGINE=" + engine,
        "--build-arg", "TORCH_INDEX=" + torch_index,
    ]
    if network:
        command += ["--network", network]
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy", "https_proxy", "no_proxy"):
        command += ["--build-arg", key]
    subprocess.run([*command, "."], cwd=ROOT, check=True)
    metadata = json.loads(subprocess.check_output(["docker", "image", "inspect", image]))[0]
    if metadata["Os"] != "linux" or metadata["Architecture"] != arch:
        raise RuntimeError("Docker image OS/architecture mismatch")
    output = ROOT / ".cache/build/artifacts/linux" / arch / ("container" + flavor)
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".cache/build") as temporary:
        payload = Path(temporary) / name
        payload.mkdir()
        for filename in ("compose.yaml", ".env.example", "README.md", "README.zh-CN.md"):
            shutil.copy2(ROOT / "packaging/deployment" / filename, payload)
        for filename in ("service.example.json", "service.cuda.example.json", "openlocalasr.service"):
            shutil.copy2(ROOT / "packaging/deployment" / filename, payload)
        if torch_index != "cpu":
            compose = (ROOT / "packaging/compose.cuda.yaml").read_text()
            start, end = compose.index("    build:"), compose.index("    image:")
            compose = compose[:start] + compose[end:]
            compose = compose.replace("openlocalasr:cuda-local", image)
            (payload / "compose.cuda.yaml").write_text(compose)
        shutil.copy2(ROOT / "LICENSE", payload / "LICENSE")
        example = payload / ".env.example"
        example.write_text(example.read_text().replace("@IMAGE@", image))
        subprocess.run(
            ["docker", "image", "save", "-o", str(payload / "image.tar"), image], check=True
        )
        (payload / "image.json").write_text(
            json.dumps(
                {
                    "product": name,
                    "version": version,
                    "tag": image,
                    "id": metadata["Id"],
                    "platform": "linux/" + arch,
                    "engines": engines,
                    "torchIndex": torch_index,
                },
                indent=2,
            )
            + "\n"
        )
        target = output / f"{name}_{version}_linux_{arch}_docker.tar.gz"
        with tarfile.open(target, "w:gz", compresslevel=1) as archive:
            archive.add(payload, arcname=name)
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arch", choices=("amd64", "arm64"), required=True)
    parser.add_argument("--build-network")
    parser.add_argument("--engine", default="funasr")
    parser.add_argument("--torch-index", choices=("cpu", "cu128"), default="cpu")
    args = parser.parse_args()
    build(args.arch, args.build_network, args.engine, args.torch_index)
