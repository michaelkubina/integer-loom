"""Registry of custom dataset generators for on-disk CSV datasets.

Configuration is loaded from `engine/data/dataset_generators.json` (or
`DATASET_GENERATORS_CONFIG` env). A dedicated `data/generators/` directory is
provided for user-provided generator modules/scripts alongside `data/datasets/`.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from app.data import dataset_loader

DATASETS_DIR = Path(__file__).resolve().parents[2] / "data" / "datasets"
GENERATORS_DIR = Path(__file__).resolve().parents[2] / "data" / "generators"
CONFIG_PATH = Path(__file__).resolve().parents[2] / "data" / "dataset_generators.json"

GENERATORS = []


def _load_config(path=None):
    path = Path(path) if path is not None else CONFIG_PATH
    if not path.exists():
        return {"generators": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {"generators": []}


def reload_generators(path=None):
    global GENERATORS
    cfg = _load_config(path)
    gens = cfg.get("generators", [])
    if not isinstance(gens, list):
        gens = []
    GENERATORS = gens
    return GENERATORS


def _register():
    if GENERATORS:
        return GENERATORS
    return reload_generators()


def default_out_path(gen, datasets_dir=None):
    """One file per custom dataset; the size lives in the settings, not the name."""
    datasets_dir = Path(datasets_dir) if datasets_dir is not None else DATASETS_DIR
    return datasets_dir / (str(gen.get("name")) + ".csv")


def regenerate_all(max_n=None, datasets_dir=None, progress=None, only_enabled=True):
    """Regenerate all registered custom datasets up to max_n (from settings if None)."""
    if max_n is None:
        try:
            max_n = dataset_loader.configured_total_carrier_size()
        except Exception:
            max_n = 100000
    max_n = int(max_n)
    datasets_dir = Path(datasets_dir) if datasets_dir is not None else DATASETS_DIR
    datasets_dir.mkdir(parents=True, exist_ok=True)
    GENERATORS_DIR.mkdir(parents=True, exist_ok=True)
    # Search paths: user generators dir, datasets dir, app data
    for p in [str(GENERATORS_DIR), str(datasets_dir), str(Path(__file__).resolve().parents[2] / "app" / "data")]:
        if p not in sys.path:
            sys.path.insert(0, p)
    gens = _register()
    results = []
    for gen in gens:
        try:
            if only_enabled and gen.get("enabled", True) is False:
                results.append({"name": gen.get("name"), "skipped": True, "ok": True})
                continue
            if progress:
                progress(gen.get("name"), max_n)
            modname = gen.get("module") or gen.get("name")
            funcname = gen.get("func") or f"generate_{gen.get('name')}"
            mod = __import__(modname, fromlist=[funcname])
            fn = getattr(mod, funcname)
            name = str(gen.get("name"))
            out = default_out_path(gen, datasets_dir)
            fn(max_n, out)
            # Drop only the numeric suffixes the old convention left behind:
            # a materialized `kl_inv.csv` shares a generator's prefix but not
            # its size suffix and must not be removed.
            stale = []
            for old in datasets_dir.glob(name + "_*.csv"):
                if old.stem[len(name) + 1:].isdigit():
                    stale.append(old)
                    try:
                        old.unlink()
                    except OSError:
                        pass
            try:
                from app.data import dataset_manifest
                manifest = dataset_manifest.load_manifest()
                entries = manifest.setdefault("datasets", {})
                for old in stale:
                    entries.pop(old.stem, None)
                entries[name] = {
                    "type": "generated",
                    "name": name,
                    "generator": modname,
                    "func": funcname,
                    "total_carrier_size": max_n,
                }
                # Only the real folder belongs in the real manifest; a test or a
                # caller writing to a scratch directory must not record it.
                if datasets_dir.resolve() == DATASETS_DIR.resolve():
                    dataset_manifest.save_manifest(manifest)
            except Exception:
                pass
            results.append({"name": name, "path": str(out), "ok": True})
        except Exception as e:
            results.append({"name": gen.get("name"), "error": str(e), "ok": False})
    return results


def regenerate_everything(max_n=None, datasets_dir=None, progress=None):
    """Regenerate every generated and materialized dataset at one total size."""
    if max_n is None:
        max_n = dataset_loader.configured_total_carrier_size()
    max_n = int(max_n)
    generated = regenerate_all(max_n, datasets_dir, progress)
    from app.data.dataset_materializer import regenerate_materialized
    materialized = regenerate_materialized(max_n, directory=datasets_dir)
    return generated + materialized


def set_enabled(name, enabled, path=None):
    cfg = _load_config(path)
    gens = cfg.get("generators", [])
    changed = False
    for g in gens:
        if isinstance(g, dict) and g.get("name") == name:
            g["enabled"] = bool(enabled)
            changed = True
            break
    if not changed:
        # add if missing
        gens.append({"name": name, "enabled": bool(enabled)})
        cfg["generators"] = gens
        changed = True
    if changed:
        save_config(cfg, path)
        reload_generators(path)
    return changed


def save_config(cfg, path=None):
    path = Path(path) if path is not None else CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    return path


# Auto-load on import
reload_generators()
