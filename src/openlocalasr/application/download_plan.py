"""Catalog-backed shopping cart and exact-compatible environment grouping."""

import hashlib

from ..domain.model_registry import ASSETS, CHECKPOINTS, load_catalog
from ..domain.model_settings import execution
from ..storage.model_catalog import valid_weights
from ..storage.offline_bundle import canonical, target_platform, validate_recipe


def model_size(spec):
    if spec.name in ASSETS:
        return sum(size for size, _ in ASSETS[spec.name]["files"].values())
    if spec.runtime in CHECKPOINTS:
        return CHECKPOINTS[spec.runtime].weight_bytes
    return None


def catalog_rows(models_dir):
    return [{"id": spec.name, "title": spec.title, "description": spec.description,
             "runtime": spec.runtime, "repository": spec.repository, "revision": spec.revision,
             "task": spec.task, "execution": execution(spec), "known_weight_bytes": model_size(spec),
             "cached": valid_weights(models_dir / spec.name, spec.runtime)}
            for spec in load_catalog(models_dir).values()]


def make_plan(body, models_dir):
    if not isinstance(body, dict) or set(body) - {"models", "device", "include_environments", "recipes"}:
        raise ValueError("invalid download selection")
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
    if not isinstance(recipes, dict) or set(recipes) - {"funasr", "whisper", "sherpa", "qwen"}:
        raise ValueError("unknown recipe engine")
    catalog = load_catalog(models_dir)
    models, groups = [], {}
    for name in sorted(set(selection)):
        spec = catalog.get(name)
        if spec is None:
            raise ValueError("unknown model: " + name)
        profile = execution(spec)
        backend = device if device in profile["devices"] else "cpu"
        engine = profile["engine"]
        if include and engine is None:
            raise ValueError(name + ": requires its specialized/native runtime; choose weights-only "
                             "or select a model with automatic environment support")
        models.append({"id": name, "title": spec.title, "runtime": spec.runtime,
                       "repository": spec.repository, "revision": spec.revision,
                       "device": backend, "precisions": profile["precisions"][backend],
                       "known_weight_bytes": model_size(spec)})
        if include:
            overrides = recipes.get(engine, {})
            if not isinstance(overrides, dict) or set(overrides) - {"requirements", "constraints"}:
                raise ValueError("recipe customization accepts requirements and constraints only")
            recipe = validate_recipe({"engine": engine, "device": backend, **overrides})
            signature = hashlib.sha256(canonical(recipe)).hexdigest()
            groups.setdefault(signature, {"id": signature, "recipe": recipe, "models": []})["models"].append(name)
    return {"models": models, "environments": list(groups.values()), "target": target_platform(),
            "known_weight_bytes": sum(item["known_weight_bytes"] or 0 for item in models),
            "unknown_weight_sizes": sum(item["known_weight_bytes"] is None for item in models),
            "shared_wheels": True}
