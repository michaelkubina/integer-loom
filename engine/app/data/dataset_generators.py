"""Load the dataset generators in `engine/data/generators/`.

A generator is one module exposing ``generate(max_n, out_path)``. It writes a
CSV with ``n`` plus one or more numeric columns for n = 2..max_n. There is no
registry: every ``.py`` file in the folder is a generator, which is the whole
extension contract (see that folder's README).

Generated datasets are local artifacts, not tracked; ``main.py --generate``
rebuilds them beside the carrier.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from app.data import dataset_loader

DATASETS_DIR = Path(__file__).resolve().parents[2] / "data" / "datasets"
GENERATORS_DIR = Path(__file__).resolve().parents[2] / "data" / "generators"


def _name(path):
    stem = path.stem
    return stem[:-len("_generator")] if stem.endswith("_generator") else stem


def _load(path):
    spec = importlib.util.spec_from_file_location("generator_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _record(name, module, max_n, datasets_dir):
    # Only the real folder belongs in the real manifest; a test or a caller
    # writing to a scratch directory must not record it.
    if datasets_dir.resolve() != DATASETS_DIR.resolve():
        return
    from app.data import dataset_manifest
    manifest = dataset_manifest.load_manifest()
    manifest.setdefault("datasets", {})[name] = {
        "type": "generated",
        "name": name,
        "generator": module,
        "func": "generate",
        "total_carrier_size": int(max_n),
    }
    dataset_manifest.save_manifest(manifest)


def regenerate_all(max_n=None, datasets_dir=None, progress=None):
    """Run every generator up to `max_n`, writing ``<name>.csv`` per module."""
    if max_n is None:
        max_n = dataset_loader.configured_total_carrier_size()
    max_n = int(max_n)
    datasets_dir = Path(datasets_dir) if datasets_dir is not None else DATASETS_DIR
    datasets_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for path in sorted(GENERATORS_DIR.glob("*.py")):
        name = _name(path)
        try:
            if progress:
                progress(name, max_n)
            out = datasets_dir / (name + ".csv")
            _load(path).generate(max_n, out)
            _record(name, path.stem, max_n, datasets_dir)
            results.append({"name": name, "path": str(out), "ok": True})
        except Exception as exc:
            results.append({"name": name, "error": str(exc), "ok": False})
    return results


def regenerate_everything(max_n=None, datasets_dir=None, progress=None):
    """Regenerate every generated and materialised dataset at one total size."""
    if max_n is None:
        max_n = dataset_loader.configured_total_carrier_size()
    max_n = int(max_n)
    generated = regenerate_all(max_n, datasets_dir, progress)
    from app.data.dataset_materializer import regenerate_materialized
    materialized = regenerate_materialized(max_n, directory=datasets_dir)
    return generated + materialized
