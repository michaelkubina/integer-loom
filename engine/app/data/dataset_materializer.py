"""Materialise a rule-language expression as a dataset CSV.

The engine already speaks the rule language over the carrier's columns, so a
formula the user can filter by can also be written out as a dataset expansion:
an `n,<field>` file in engine/data/datasets/ that load_dataset reads back and
aligns to the carrier like any other. The canonical carrier stays untouched --
this only ever adds a derived column beside it.

A materialised dataset always covers the total carrier size, even when the
engine currently holds a smaller slice, so the file stays in sync with the one
carrier and never needs a second copy.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from app.data.dataset_loader import DATASETS_DIR


def _full_engine(total, skip=()):
    """An engine over the whole carrier plus every usable dataset.

    Materialized expressions may name fields from generated or hand-written
    datasets, so those have to be present when the formula is evaluated again.
    `skip` leaves out the materialized files about to be rewritten.
    """
    from app.data.dataset_loader import (
        load_carrier, load_dataset, list_datasets)
    from app.core.filter_engine import FilterEngine
    engine = FilterEngine(load_carrier(size=total, limit=total))
    for info in list_datasets(carrier_size=total):
        if info["name"] in skip or not info["ok"]:
            continue
        try:
            res = load_dataset(info["path"], carrier_n=engine.n,
                               reserved=engine.reserved_rule_names())
            engine.set_dataset_columns(info["name"], res["n"], res["columns"])
        except Exception:
            continue
    return engine


def materialize(engine, name, expr, directory=None, overwrite=False,
                total_size=None):
    """Write `n,<name>` for the carrier, from `expr`. Returns the path.

    The name may not be one a rule already uses -- a canonical column, a
    dataset field, a macro or a rule function -- by the convention that refuses
    those names to any dataset. A file that already exists is refused unless
    `overwrite`. `total_size` is the regeneration target; without it the
    configured total is used.
    """
    name = str(name).strip()
    if not name or not name.isidentifier():
        raise ValueError("a field name must be a valid identifier")
    if name in engine.reserved_rule_names() or name in engine.macros:
        raise ValueError(
            "%r is already a name a rule can use. Rename the field; a "
            "dataset never replaces a canonical one." % name)
    from app.data.dataset_loader import configured_total_carrier_size
    total = (int(total_size) if total_size is not None
             else configured_total_carrier_size())
    # n_max, not len(n): the carrier is n = 2..N, so its row count is one short
    # of the size and a len comparison would rebuild on every call.
    if engine.n_max < total:
        engine = _full_engine(total)
    vals = engine.evaluate_values(expr)
    if vals is None:
        raise ValueError("the expression does not give one value per row")
    d = Path(directory) if directory is not None else DATASETS_DIR
    d.mkdir(parents=True, exist_ok=True)
    path = d / ("%s.csv" % name)
    if path.exists() and not overwrite:
        raise ValueError("%s already exists" % path.name)
    pd.DataFrame({"n": np.asarray(engine.n), name: vals}).to_csv(path, index=False)
    if d.resolve() == DATASETS_DIR.resolve():
        try:
            from app.data import dataset_manifest
            dataset_manifest.record_dataset(name, {
                "type": "materialized",
                "name": name,
                "expr": str(expr),
                "total_carrier_size": int(total),
            })
        except Exception:
            pass
    return path


def regenerate_materialized(total_size, directory=None, progress=None):
    """Recompute every manifest-listed materialised dataset at `total_size`."""
    from app.data import dataset_manifest
    from app.data.dataset_loader import load_dataset
    entries = dataset_manifest.load_manifest().get("datasets", {})
    todo = {name: e for name, e in entries.items()
            if isinstance(e, dict) and e.get("type") == "materialized"
            and e.get("expr")}
    if not todo:
        return []
    engine = _full_engine(int(total_size), skip=set(todo))
    results = []
    for name, entry in todo.items():
        try:
            if progress:
                progress(name, total_size)
            path = materialize(engine, name, entry["expr"],
                               directory=directory, overwrite=True,
                               total_size=total_size)
            # Make the fresh values available to later formulas.
            res = load_dataset(path, carrier_n=engine.n,
                               reserved=engine.reserved_rule_names())
            engine.set_dataset_columns(name, res["n"], res["columns"])
            results.append({"name": name, "path": str(path), "ok": True})
        except Exception as exc:
            results.append({"name": name, "error": str(exc), "ok": False})
    return results
