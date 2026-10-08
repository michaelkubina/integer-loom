"""Carrier switching: a second load completes and clears its busy state.

`_read_catalog` destroys the previous rows before rebuilding, and that path
only runs on the *second* scan -- at startup there is nothing to destroy. A
load therefore first hit it exactly when the user switched datasets, and a
failure there left `_loading` set with the busy overlay up, which reads as an
eternal "Loading dataset…". This pins the switch: it completes, the new
carrier's rows are in place, and the busy state is clear.
"""

from __future__ import annotations


def run(ctx):
    win = ctx.win
    from app.data import dataset_loader
    small = dataset_loader.DATASETS_DIR / "spectral_geometry_dataset_1_000.csv"

    ctx.chk("switch target exists", small.exists(), str(small))
    # The startup scan left rows to destroy; that rebuild is what the switch
    # exercises and what a fresh single load never reaches.
    ctx.chk("catalog rows present before the switch",
            len(win.catalog_rows) > 0, "rows=%d" % len(win.catalog_rows))

    ok = win._load_dataset(str(small))
    ctx.chk("a carrier switch completes", ok)
    ctx.chk("the new carrier has its rows",
            len(win.engine.n) == 999, "rows=%d" % len(win.engine.n))
    ctx.chk("the loading flag is clear", win._loading is False)
    ctx.chk("the busy overlay is hidden",
            not getattr(win, "_busy_label", None) or
            not win._busy_label.isVisible())
    return True
