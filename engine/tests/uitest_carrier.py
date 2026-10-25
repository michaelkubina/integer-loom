"""Carrier loading: one total carrier, sliced by the loaded size.

`_read_catalog` destroys the previous rows before rebuilding, and that path
only runs on the *second* scan -- at startup there is nothing to destroy. A
reload therefore hits it exactly when the loaded size changes, and a failure
there left `_loading` set with the busy overlay up, which reads as an eternal
"Loading carrier…". This pins the reload: it completes, the slice is in place,
and the busy state is clear.

It also pins deleting a set from the folder. That path unlinked the file and
stopped there: the set stayed in the engine, went on filtering and drawing,
and the manifest went on naming a file that was no longer there. Nothing ran
it -- the confirmation is a modal, and no check had ever reached it.
"""

from __future__ import annotations


def run(ctx):
    win = ctx.win
    from app.data import dataset_loader
    total = dataset_loader.configured_total_carrier_size()
    path = dataset_loader.carrier_path(total)

    ctx.chk("the single carrier exists", path.exists(), str(path))
    # The startup scan left rows to destroy; that rebuild is what the reload
    # exercises and what a fresh single load never reaches.
    ctx.chk("catalog rows present before the reload",
            len(win.catalog_rows) > 0, "rows=%d" % len(win.catalog_rows))

    # A member above the loaded slice is what a clipped view would lose.
    raw_name = "uitest_raw_probe"
    win.engine.add_series(raw_name, [6, 28, 496, 99_991])
    raw_before = {name: len(vals)
                  for name, vals in win.engine.series_raw.items()}
    loaded = min(1000, total)
    ok = win.sidebar._reload_engine(total=total, loaded=loaded)
    ctx.chk("a loaded-size change completes", ok)
    ctx.chk("the slice reaches the requested n",
            win.engine.n_max == loaded,
            "n_max=%d want=%d" % (win.engine.n_max, loaded))
    ctx.chk("the reload keeps series members outside the loaded slice",
            all(len(win.engine.series_raw.get(name, ())) == count
                for name, count in raw_before.items()),
            "before=%s after=%s"
            % (raw_before, {n: len(v)
                            for n, v in win.engine.series_raw.items()}))
    win.engine.remove_series(raw_name)
    ctx.chk("the loading flag is clear", win._loading is False)
    ctx.chk("the busy overlay is hidden",
            not getattr(win, "_busy_label", None) or
            not win._busy_label.isVisible())

    # ---- deleting a set takes it out of the engine too -------------------
    # A real set written through the real store, so the manifest owns it and
    # the file is genuinely on disk when the delete runs.
    from PySide6.QtWidgets import QMessageBox
    from app.data.series_store import SERIES_DIR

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
