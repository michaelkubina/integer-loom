"""Carrier switching: a second load completes and clears its busy state.

`_read_catalog` destroys the previous rows before rebuilding, and that path
only runs on the *second* scan -- at startup there is nothing to destroy. A
load therefore first hit it exactly when the user switched carriers, and a
failure there left `_loading` set with the busy overlay up, which reads as an
eternal "Loading carrier…". This pins the switch: it completes, the new
carrier's rows are in place, and the busy state is clear.

It also pins deleting a set from the folder. That path unlinked the file and
stopped there: the set stayed in the engine, went on filtering and drawing,
and the manifest went on naming a file that was no longer there. Nothing ran
it -- the confirmation is a modal, and no check had ever reached it.
"""

from __future__ import annotations


def run(ctx):
    win = ctx.win
    from app.data import dataset_loader
    small = dataset_loader.CARRIERS_DIR / "spectral_geometry_dataset_1_000.csv"

    ctx.chk("switch target exists", small.exists(), str(small))
    # The startup scan left rows to destroy; that rebuild is what the switch
    # exercises and what a fresh single load never reaches.
    ctx.chk("catalog rows present before the switch",
            len(win.catalog_rows) > 0, "rows=%d" % len(win.catalog_rows))

    ok = win._load_carrier(str(small))
    ctx.chk("a carrier switch completes", ok)
    ctx.chk("the new carrier has its rows",
            len(win.engine.n) == 999, "rows=%d" % len(win.engine.n))
    ctx.chk("the loading flag is clear", win._loading is False)
    ctx.chk("the busy overlay is hidden",
            not getattr(win, "_busy_label", None) or
            not win._busy_label.isVisible())

    # ---- deleting a set takes it out of the engine too -------------------
    # A real set written through the real store, so the manifest owns it and
    # the file is genuinely on disk when the delete runs.
    from PySide6.QtWidgets import QMessageBox
    from app.data.series_store import SERIES_DIR
    from app.ui import sidebar_manager as sm

    name = "uitest_catalog_probe"
    path = SERIES_DIR / ("%s.txt" % name)
    try:
        win.engine.add_series(name, [6, 28, 496])
        win._save_series(silent=True)
        app = ctx.app
        app.processEvents()

        answered = []
        real_q = QMessageBox.question

        def _yes(*_a, **_k):
            answered.append(True)
            return QMessageBox.Yes
        QMessageBox.question = staticmethod(_yes)
        try:
            removed = win.sidebar._delete_catalog_entry(name, path.name)
        finally:
            QMessageBox.question = real_q

        ctx.chk("deleting a set from the folder removes it from the engine",
                removed and answered
                and name not in win.engine.series
                and name not in win.engine.series_raw
                and not path.exists(),
                "removed=%s asked=%s in-engine=%s on-disk=%s"
                % (removed, bool(answered), name in win.engine.series,
                   path.exists()))
        app.processEvents()
    finally:
        win.engine.remove_series(name)
        if path.exists():
            path.unlink()
        win._save_series(silent=True)

    # ---- the switch must not leave the managers holding the old engine ----
    # rebind gives the window a new engine. The managers cached the old one at
    # construction, so everything they touched afterwards went to an orphan: a
    # series added after a switch never reached the view, while the bar showed
    # a row and a count as though it had. Nothing here is visible from the
    # window alone -- the row is built either way -- so it is asserted on the
    # engine the view actually draws from.
    ctx.chk("every manager follows the window onto the new engine",
            win.sidebar.engine is win.engine
            and win.macro_manager.engine is win.engine
            and win.session.engine is win.engine
            and win.canvas.engine is win.engine,
            "sidebar=%s macro=%s session=%s canvas=%s"
            % (win.sidebar.engine is win.engine,
               win.macro_manager.engine is win.engine,
               win.session.engine is win.engine,
               win.canvas.engine is win.engine))

    after = "uitest_after_switch"
    try:
        win._add_series(name=after, values=[6, 28, 496])
        ctx.chk("a series added after a carrier switch reaches the view",
                after in win.engine.series
                and after in win.engine.series_raw
                and after in win.sidebar.series_rows,
                "engine=%s raw=%s row=%s"
                % (after in win.engine.series, after in win.engine.series_raw,
                   after in win.sidebar.series_rows))
    finally:
        win.engine.remove_series(after)
        win._save_series(silent=True)
    return True
