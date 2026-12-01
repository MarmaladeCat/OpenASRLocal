"""Catalog-backed shopping cart and exact-compatible environment grouping."""

import hashlib

from ..domain.benchmark_results import model_result, reference_results
from ..domain.environment_profiles import PROFILES, describe, supported, title
from ..domain.model_presentation import presentation
from ..domain.model_registry import load_catalog
from ..domain.model_settings import execution
from ..storage.model_catalog import valid_weights
from ..storage.model_inventory import pinned_inventory
from ..storage.offline_bundle import canonical, target_platform, validate_recipe
from .download_target import download_target

MODEL_FAMILIES = {
    "qwen3_asr_0_6b": "qwen3_asr_06b", "qwen3_asr_06b": "qwen3_asr_06b",
    "qwen3_asr_1_7b": "qwen3_asr_17b", "qwen3_asr_17b": "qwen3_asr_17b",
    "sensevoice_small": "funasr_sensevoice_small", "funasr_sensevoice_small": "funasr_sensevoice_small",
}

# Keep existing service deployments/imports compatible, but offer one 1.7B
# implementation in the downloader. The Transformers adapter shares the catalog
# environment with Voxtral; the toolkit adapter has a separate dependency stack.
HIDDEN_DOWNLOAD_MODELS = {"qwen3_asr_17b"}


def model_size(spec):
    item = pinned_inventory(spec)
    return item["weight_bytes"] if item else None


def catalog_rows(models_dir, torch_index="", target=None):
    target = download_target(target)
    reference = reference_results()
    return [{"id": spec.name, "family": MODEL_FAMILIES.get(spec.name, spec.name),
             "title": spec.title, "description": spec.description,
             **presentation(spec), "benchmark": model_result(spec.name, reference),
             "inventory": pinned_inventory(spec),
               "environment": describe(execution(spec)["engine"], target, torch_index),
             "runtime": spec.runtime, "repository": spec.repository, "revision": spec.revision,
             "task": spec.task, "execution": execution(spec), "known_weight_bytes": model_size(spec),
             "cached": valid_weights(models_dir / spec.name, spec.runtime)}
            for spec in load_catalog(models_dir).values() if spec.name not in HIDDEN_DOWNLOAD_MODELS]


def make_plan(body, models_dir, torch_index=""):
    if not isinstance(body, dict) or set(body) - {"models", "device", "include_environments", "recipes", "target"}:
        raise ValueError("invalid download selection")
    target = download_target(body["target"]) if body.get("target") else target_platform()
    selection = body.get("models")
    if not isinstance(selection, list) or not 1 <= len(selection) <= 100 or any(
        not isinstance(name, str) for name in selection
    ):
        raise ValueError("select 1..100 catalog models")
    device = body.get("device", "cpu")
    include = body.get("include_environments", True)
    if device not in {"cpu", "cuda"} or type(include) is not bool:
        raise ValueError("invalid backend or environment policy")
    recipes = body.get("recipes", {})
    if not isinstance(recipes, dict) or set(recipes) - set(PROFILES):
        raise ValueError("unknown recipe engine")
    catalog = load_catalog(models_dir)
    models, groups = [], {}
    families = set()
    for name in sorted(set(selection)):
        spec = catalog.get(name)
        if spec is None:
            raise ValueError("unknown model: " + name)
        family = MODEL_FAMILIES.get(name, name)
        if family in families:
            raise ValueError("select one adapter per model family: " + family)
        families.add(family)
        profile = execution(spec)
        backend = device if device in profile["devices"] else "cpu"
        engine = profile["engine"]
        if include and engine and not supported(engine, target):
            raise ValueError(name + ": its complete runtime is unavailable on this OS/architecture")
        if include and engine is None:
            raise ValueError(name + ": requires its specialized/native runtime; choose weights-only "
                             "or select a model with automatic environment support")
        models.append({"id": name, "title": spec.title, "runtime": spec.runtime,
                       "repository": spec.repository, "revision": spec.revision,
                       "device": backend, "precisions": profile["precisions"][backend],
                        "known_weight_bytes": model_size(spec)})
        models[-1].update(inventory=pinned_inventory(spec),
                           environment=describe(engine, target, torch_index))
        if include:
            overrides = recipes.get(engine, {})
            if not isinstance(overrides, dict) or set(overrides) - {"requirements", "constraints"}:
                raise ValueError("recipe customization accepts requirements and constraints only")
            recipe = validate_recipe({"engine": engine, "device": backend, **overrides})
            signature = hashlib.sha256(canonical(recipe)).hexdigest()
            groups.setdefault(signature, {"id": signature, "recipe": recipe, "models": [],
                                           "title": title(engine, torch_index)})["models"].append(name)
    return {"models": models, "environments": list(groups.values()), "target": target,
            "known_weight_bytes": sum(item["known_weight_bytes"] or 0 for item in models),
            "unknown_weight_sizes": sum(item["known_weight_bytes"] is None for item in models),
            "shared_wheels": True}
