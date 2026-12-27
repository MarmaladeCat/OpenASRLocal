"""Online preparation and portable export; also usable without the ASR frameworks."""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import ProxyHandler, build_opener

from .. import __version__
from ..application.download_target import TARGETS, download_target
from ..domain.environment_profiles import PROFILES, for_adapter, supported, torch_requirements
from ..domain.model_registry import check_model_selection, load_catalog
from ..storage.model_catalog import ModelDownloads
from ..storage.offline_bundle import (
    create_bundle,
    create_collection,
    target_platform,
    validate_recipe,
)


def endpoint(value):
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise ValueError("download endpoint must be a nonempty HTTP(S) URL")
    parsed = urlparse(value)
    if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment):
        raise ValueError("download endpoints require HTTP(S), without embedded credentials or query")
    return value.rstrip("/")


def download_model(name, root, hf_endpoint, proxy=None):
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy}) if proxy else ProxyHandler())
    manager = ModelDownloads(root, opener.open, hf_endpoint)
    job = manager.start(name)
    while job["state"] not in {"ready", "error"}:
        time.sleep(0.25)
        with manager.lock:
            job = dict(manager.jobs[name])
    if job["state"] == "error":
        raise ValueError(job["error"])


def run(command, env):
    # Do not print URLs or inherited proxy credentials into the bundle.
    subprocess.run(list(map(str, command)), check=True, env=env)


def prepare_wheels(destination, recipe, product_wheel, index_url, torch_index, proxy=None,
                   runner=run, shared_cache=None):
    recipe = validate_recipe(recipe)
    if not supported(recipe["engine"], target_platform()):
        raise ValueError("complete environment is unavailable on this OS/architecture")
    if sys.version_info[:2] != (3, 12):
        raise ValueError("prepare dependencies with Python 3.12 on the target OS/architecture")
    wheel = Path(product_wheel)
    if not wheel.is_file() or not wheel.name.startswith(f"openlocalasr-{__version__}-") or wheel.suffix != ".whl":
        raise ValueError("provide the matching release OpenLocalASR wheel with --product-wheel")
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1",
           "PIP_NO_INPUT": "1"}
    for key in list(env):
        if key.startswith("PIP_") and key not in {"PIP_CONFIG_FILE", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_NO_INPUT"}:
            del env[key]
    if proxy:
        env.update(HTTP_PROXY=proxy, HTTPS_PROXY=proxy, http_proxy=proxy, https_proxy=proxy)
        env.update(NO_PROXY="", no_proxy="")
    links = []
    if shared_cache:
        shared_cache = Path(shared_cache).resolve()
        shared_cache.mkdir(parents=True, exist_ok=True)
        links = ["--find-links", str(shared_cache)]
        env["PIP_CACHE_DIR"] = str(shared_cache.parent / "pip-cache")
    pip = [sys.executable, "-m", "pip", "--isolated"]
    # Proxy environment variables still apply in pip isolated mode.
    with tempfile.TemporaryDirectory(prefix=".resolve-", dir=destination.parent) as temporary:
        temp = Path(temporary)
        if shared_cache:
            # A flat, disposable link view keeps pip arguments bounded on Windows,
            # while the persistent cache can retain multiple hashes of one filename.
            cached = temp / "cached"
            cached.mkdir()
            for source in sorted(shared_cache.rglob("*.whl")):
                target = cached / source.name
                if not target.exists():
                    try:
                        os.link(source, target)
                    except OSError:
                        shutil.copyfile(source, target)
            links = ["--find-links", str(cached)]
        constraints = temp / "constraints.txt"
        constraints.write_text("\n".join(recipe["constraints"]), encoding="utf-8")
        selected = []
        if PROFILES[recipe["engine"]]["torch"] or recipe["device"] == "cuda":
            runner([*pip, "download", "--only-binary=:all:", "--no-deps", "--dest", temp, *links,
                 "--index-url", torch_index, "-c", constraints,
                 *torch_requirements(recipe, torch_index)], env)
            selected = sorted(temp.glob("*.whl"))
        # Build source-only dependencies online; the offline service receives only wheels.
        runner([*pip, "wheel", "--prefer-binary", "--wheel-dir", destination, *links,
             "--index-url", index_url, "-c", constraints, *selected,
              str(wheel.resolve()) + "[" + recipe["engine"] + "]", *recipe["requirements"]], env)
        supplement = PROFILES[recipe["engine"]].get("supplement")
        if supplement:
            from .environment_wheels import prebuilt_native, source_wheel
            if supplement == "wenet-native":
                cache = (shared_cache.parent if shared_cache else destination.parent) / "frontend-cache"
                native = prebuilt_native(wheel, cache)
                shutil.copyfile(native, destination / native.name)
            else:
                source_wheel(destination, supplement, proxy)
        # Ensure the wheelhouse resolves with networking disabled before publishing it.
        runner([*pip, "install", "--dry-run", "--ignore-installed", "--no-index",
             "--find-links", destination, *sorted(destination.glob("*.whl")),
             "openlocalasr[" + recipe["engine"] + "]==" + __version__], env)
    return {"recipe": recipe, "target": target_platform()}


def prepare_target(root, destination, recipe, product, index, torch_index, proxy, target):
    """Resolve and check a locked bundle for a destination, never using host pip tags."""
    from .dependency_inventory import download_locked, resolve_wheels
    from .download_worker import supplemental_file

    if not supported(recipe["engine"], target):
        raise ValueError("complete environment is unavailable on the selected target")
    if not product.is_file() or not product.name.startswith(f"openlocalasr-{__version__}-") or product.suffix != ".whl":
        raise ValueError("provide the matching release OpenLocalASR wheel with --product-wheel")
    settings = {"index_url": index, "torch_index": torch_index, "target": target,
                "proxy": proxy or "", "connection": "proxy" if proxy else "environment"}
    opener = build_opener(ProxyHandler({"http": proxy, "https": proxy}) if proxy else ProxyHandler())

    def progress(**item):
        if item["state"] == "ready":
            print("Verified:", item["name"], item["version"])

    supplement = supplemental_file(root, recipe["engine"], product, proxy, target)
    files = resolve_wheels(root, recipe, product, settings, opener.open, lambda **item: None)
    if supplement:
        files.append(supplement)
    download_locked(files, destination, root, opener.open, progress)
    resolve_wheels(root, recipe, destination / product.name, settings, opener.open,
                   lambda **item: None, wheelhouse=destination)
    return {"recipe": recipe, "target": target}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in {"model", "bundle"}:
        from ..api.downloader import main as web_main
        return web_main(argv[1:] if argv and argv[0] == "web" else argv)
    parser = argparse.ArgumentParser(description="OpenLocalASR model/dependency downloader and offline packager",
        epilog="No arguments starts the WebUI. Use web --host 127.0.0.1 --port 10096 (web --help for options).")
    sub = parser.add_subparsers(dest="action", required=True)
    model = sub.add_parser("model", help="download one catalog model into a chosen directory")
    model.add_argument("name")
    model.add_argument("--models-dir", type=Path, required=True)
    bundle = sub.add_parser("bundle", help="prepare models and/or a wheel environment and export a ZIP")
    bundle.add_argument("--model", action="append", default=[], help="repeat for multiple catalog models")
    bundle.add_argument("--models-dir", type=Path, required=True, help="local models/cache directory")
    bundle.add_argument("--recipe", type=Path, help="JSON engine/device/requirements/constraints")
    bundle.add_argument("--target", choices=TARGETS,
                        help="destination OS/architecture for --recipe (default: this host)")
    bundle.add_argument("--product-wheel", type=Path, help="matching release wheel, required with --recipe")
    bundle.add_argument("--output", type=Path, required=True)
    bundle.add_argument("--work-dir", type=Path, required=True, help="download/staging directory")
    bundle.add_argument("--local-only", action="store_true", help="package existing models without downloading")
    bundle.add_argument("--index-url", default="https://pypi.org/simple")
    bundle.add_argument("--tsinghua", action="store_true", help="use Tsinghua PyPI mirror")
    bundle.add_argument("--torch-index", help="PyTorch wheel index; defaults to cpu or cu128")
    for command in (model, bundle):
        command.add_argument("--hf-endpoint", default=os.getenv("HF_ENDPOINT", "https://huggingface.co"))
        command.add_argument("--proxy", help="HTTP(S) proxy; alternatively use HTTPS_PROXY/HTTP_PROXY")
    args = parser.parse_args(argv)
    try:
        hf_endpoint = endpoint(args.hf_endpoint)
        if args.proxy:
            parsed = urlparse(args.proxy)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("--proxy must be an HTTP(S) proxy URL")
            os.environ.update(NO_PROXY="", no_proxy="")
        if args.action == "model":
            download_model(args.name, args.models_dir, hf_endpoint, args.proxy)
            print("Model available:", args.name)
            return
        if args.target and not args.recipe:
            raise ValueError("--target requires --recipe; model weights alone are portable")
        if not args.model and not args.recipe:
            raise ValueError("select at least one --model or --recipe")
        if args.recipe and not args.product_wheel:
            raise ValueError("--recipe requires --product-wheel")
        catalog = load_catalog(args.models_dir)
        if len(set(args.model)) != len(args.model) or any(name not in catalog for name in args.model):
            raise ValueError("unknown or duplicate model")
        check_model_selection(args.model)
        if args.output.exists():
            raise ValueError("output package already exists")
        args.work_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="offline-", dir=args.work_dir) as temporary:
            payload = Path(temporary)
            models = []
            for name in args.model:
                spec = catalog[name]
                if not args.local_only:
                    download_model(name, args.models_dir, hf_endpoint, args.proxy)
                source = args.models_dir / name
                # CLI copies only regular local model files, never a Hub cache symlink.
                from ..storage.offline_bundle import inventory
                inventory(source)
                shutil.copytree(source, payload / "models" / name,
                                ignore=shutil.ignore_patterns(".git", ".cache", "__pycache__"))
                models.append({"id": name, "runtime": spec.runtime, "repository": spec.repository,
                               "revision": spec.revision})
            environment = None
            if args.recipe:
                recipe = validate_recipe(json.loads(args.recipe.read_text(encoding="utf-8")))
                index = endpoint("https://pypi.tuna.tsinghua.edu.cn/simple" if args.tsinghua else args.index_url)
                torch_index = endpoint(args.torch_index or "https://download.pytorch.org/whl/" +
                                       ("cpu" if recipe["device"] == "cpu" else "cu128"))
                if args.target:
                    environment = prepare_target(args.work_dir, payload / "wheels", recipe,
                                                 args.product_wheel, index, torch_index, args.proxy,
                                                 download_target(args.target))
                else:
                    environment = prepare_wheels(payload / "wheels", recipe, args.product_wheel,
                                                 index, torch_index, args.proxy)
            if environment and models:
                from .download_worker import prepare_local
                if any(for_adapter(m["runtime"]) != recipe["engine"] for m in models):
                    raise ValueError("all models must match the recipe engine")
                sources = {p.name: p for p in (payload / "wheels").glob("*.whl")}
                environments = [{**environment, "model": m["id"],
                                 "wheels": ["wheels/" + name for name in sources]} for m in models]
                asyncio.run(prepare_local(args.work_dir, environments, sources, payload, in_worker=False))
                manifest = create_collection(payload, args.output, models, catalog, environments)
            else:
                manifest = create_bundle(payload, args.output, models, catalog, environment)
        print("Created:", args.output, "files:", len(manifest["files"]))
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Downloader failed: {error}\n")


if __name__ == "__main__":
    main()
