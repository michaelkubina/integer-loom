"""Manifest for custom datasets/materialized fields tracking origin and formula."""
from __future__ import annotations
import json
from pathlib import Path

MANIFEST_PATH = Path(__file__).resolve().parents[2] / "data" / "datasets_manifest.json"


def load_manifest(path=None):
    path = Path(path) if path is not None else MANIFEST_PATH
    if not path.exists():
        return {"datasets": {}}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            if "datasets" not in data or not isinstance(data.get("datasets"), dict):
                data["datasets"] = {}
            return data
    except Exception:
        pass
    return {"datasets": {}}


def save_manifest(manifest, path=None):
    path = Path(path) if path is not None else MANIFEST_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    return path


def record_dataset(name, entry, path=None):
    m = load_manifest(path)
    m.setdefault("datasets", {})[name] = entry
    save_manifest(m, path)
    return m


def remove_dataset(name, path=None):
    m = load_manifest(path)
    if name in m.get("datasets", {}):
        m["datasets"].pop(name)
        save_manifest(m, path)
    return m


def get_entry(name, path=None):
    m = load_manifest(path)
    return m.get("datasets", {}).get(name)
