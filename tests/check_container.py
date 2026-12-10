"""Exercise the actual LocalASR CPU image using an isolated, empty model volume."""

import argparse
import json
import subprocess
import tarfile
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def docker(*arguments):
    return subprocess.check_output(["docker", *arguments], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="openlocalasr:local")
    parser.add_argument("--bundle", type=Path, help="also validate an exported deployment archive")
    parser.add_argument("--engine", choices=("funasr", "none"), default="funasr")
    args = parser.parse_args()
    full = False
    if args.bundle:
        with tarfile.open(args.bundle) as archive:
            record = json.load(archive.extractfile("OpenLocalASR/image.json"))
            expected = {
                "OpenLocalASR",
                "OpenLocalASR/image.tar",
                "OpenLocalASR/image.json",
                "OpenLocalASR/compose.yaml",
                "OpenLocalASR/.env.example",
                "OpenLocalASR/README.md",
                "OpenLocalASR/README.zh-CN.md",
                "OpenLocalASR/LICENSE",
                "OpenLocalASR/service.example.json",
                "OpenLocalASR/service.cuda.example.json",
                "OpenLocalASR/openlocalasr.service",
                "OpenLocalASR/downloader-container.sh",
            }
            if record.get("engines") == ["catalog"]:
                full = True
                expected.add("OpenLocalASR/compose.gpu.yaml")
            elif record.get("torchIndex", "cpu") != "cpu":
                expected.add("OpenLocalASR/compose.cuda.yaml")
            assert set(archive.getnames()) == expected, "unexpected files in deployment bundle"
            assert archive.getmember("OpenLocalASR/image.tar").size > 0
            assert (
                archive.extractfile("OpenLocalASR/LICENSE").read()
                == (Path(__file__).resolve().parents[1] / "LICENSE").read_bytes()
            )
            actual = json.loads(docker("image", "inspect", args.image))[0]
            assert record["id"] == actual["Id"] and record["tag"] == args.image
            assert record["platform"] == actual["Os"] + "/" + actual["Architecture"]
            assert b"@IMAGE@" not in archive.extractfile("OpenLocalASR/.env.example").read()
            assert b"build:" not in archive.extractfile("OpenLocalASR/compose.yaml").read()
            if not record.get("engines"):
                args.engine = "none"
        print(
            "PASS LocalASR deployment archive: matching image, standalone Compose, no model weights"
        )
    name = "openlocalasr-test-" + uuid.uuid4().hex[:12]
    volume = name + "-models"
    docker("volume", "create", volume)
    try:
        docker(
            "run",
            "-d",
            "--name",
            name,
            "--health-interval=1s",
            "-p",
            "127.0.0.1::10095",
            "-v",
            volume + ":/models",
            "-e",
            "OPENLOCALASR_MODEL=",
            args.image,
        )
        info = json.loads(docker("inspect", name))[0]
        port = info["NetworkSettings"]["Ports"]["10095/tcp"][0]["HostPort"]
        base = f"http://127.0.0.1:{port}"
        for _ in range(100):
            try:
                with urlopen(base + "/health", timeout=0.5) as response:
                    health = json.load(response)
                assert health == {"service": "OpenLocalASR", "status": "unconfigured"}
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise RuntimeError("LocalASR API readiness timeout")
        try:
            urlopen(base + "/v1/models").close()
            raise AssertionError("Unauthenticated models request was accepted")
        except HTTPError as error:
            assert error.code == 401
            error.close()
        with urlopen(base + '/v1/admin/auth/status') as response:
            status = json.load(response)
        with urlopen(Request(base + '/v1/admin/auth/setup', headers={'Content-Type':'application/json'},
            data=json.dumps({'password':'container-fixture-password', 'confirmPassword':'container-fixture-password',
                             'setupChallenge':status['setupChallenge']}).encode())) as response:
            token = json.load(response)['token']
        request = Request(base + "/v1/models", headers={"Authorization": "Bearer " + token})
        with urlopen(request) as response:
            models = json.load(response)
        assert models["status"] == "unconfigured" and models["models"]
        with urlopen(Request(base + "/admin/downloads/api/catalog",
                             headers={"Authorization": "Bearer " + token})) as response:
            downloads = json.load(response)
        assert downloads["embedded"] and downloads["product_wheel_available"]
        for asset in ("", "app.js", "style.css"):
            with urlopen(base + "/admin/downloads/" + asset) as response:
                assert response.status == 200 and response.read()
        docker(
            "exec",
            name,
            "python",
            "-c",
            ("import aiohttp,websockets; from openlocalasr.api.downloader import DownloadQueue"
             if args.engine == "none" else
             "import torch,torchaudio,funasr,modelscope; "
             + ("assert torch.version.cuda and not torch.cuda.is_available()" if full
                else "assert torch.version.cuda is None")),
        )
        assert "models-dir" in docker("exec", name, "openlocalasr-download", "--help")
        for _ in range(50):
            if docker("inspect", "--format", "{{.State.Health.Status}}", name) == "healthy":
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("LocalASR container healthcheck failed")
        print(
            "PASS LocalASR container: selected runtime imports, authenticated downloads/model API, "
            "healthcheck; no weights downloaded"
        )
    finally:
        subprocess.run(
            ["docker", "rm", "-f", name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        docker("volume", "rm", volume)


if __name__ == "__main__":
    main()
