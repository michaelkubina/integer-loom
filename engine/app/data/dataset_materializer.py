"""Materialise a rule-language expression as a dataset CSV.

The engine already speaks the rule language over the carrier's columns, so a
formula the user can filter by can also be written out as a dataset expansion:
an `n,<field>` file in engine/data/datasets/ that load_dataset reads back and
aligns to the carrier like any other. The canonical carrier stays untouched --
this only ever adds a derived column beside it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from app.data.dataset_loader import DATASETS_DIR


def materialize(engine, name, expr, directory=None, overwrite=False):
    """Write `n,<name>` for the carrier, from `expr`. Returns the path.

    The name may not be one a rule already uses -- a canonical column, a
    dataset field, a macro or a rule function -- by the convention that refuses
    those names to any dataset. A file that already exists is refused unless
    `overwrite`.
    """
    name = str(name).strip()
    if not name or not name.isidentifier():
        raise ValueError("a field name must be a valid identifier")
    if name in engine.reserved_rule_names() or name in engine.macros:
        raise ValueError(
            "%r is already a name a rule can use. Rename the field; a "
            "dataset never replaces a canonical one." % name)
    vals = engine.evaluate_values(expr)
    if vals is None:
        raise ValueError("the expression does not give one value per row")
    d = Path(directory) if directory is not None else DATASETS_DIR
    d.mkdir(parents=True, exist_ok=True)
    path = d / ("%s.csv" % name)
    if path.exists() and not overwrite:
        raise ValueError("%s already exists" % path.name)
    pd.DataFrame({"n": np.asarray(engine.n), name: vals}).to_csv(path, index=False)
    return path
