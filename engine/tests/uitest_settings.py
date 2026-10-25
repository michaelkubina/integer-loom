"""UI checks: the appearance controls in the action bar.

Themes and ramps are data (app/ui/theme.py), so what is asserted here is the
surface around it: the theme and ramp boxes live in the bar's middle area,
they point at the theme and ramp actually in use, and choosing either one
re-skins the window, repaints the scene and writes the session. The colour-by
box does the same for the field the ramp encodes. The suite always restores
the dark theme, its ramp and Omega, so a later suite never runs against a skin
it did not ask for.
"""


from __future__ import annotations

from pathlib import Path


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    from app.ui import theme
    from PySide6.QtWidgets import QWidget
    import app.ui.window as w

    old_theme = theme.active_theme()
    old_ramp = theme.active_ramp()
    old_colour = win.engine.color_count_key()
    try:
        # ---- the boxes are in the bar's middle area ------------------------
        areas = [a for a in win.bar_tools.findChildren(QWidget)
                 if a.objectName() == "barArea"]
        chk("theme, ramp and colour-by sit in the bar's middle area",
            len(areas) == 3 and areas[1].isAncestorOf(win.theme_combo)
            and areas[1].isAncestorOf(win.ramp_combo)
            and areas[1].isAncestorOf(win.colour_combo),
            "areas=%d" % len(areas))
        # No gear, no settings popover: the appearance live in the bar now.
        chk("the settings gear is gone",
            not hasattr(win, "gear_btn")
            and not hasattr(win, "_settings_pop"),
            "gear_btn=%s _settings_pop=%s"
            % (hasattr(win, "gear_btn"), hasattr(win, "_settings_pop")))

        # ---- the boxes mirror the theme and ramp in use --------------------
        def boxes():
            return (win.theme_combo.currentData(),
                    win.ramp_combo.currentData(),
                    win.colour_combo.currentData())

        chk("the boxes mirror the active theme, ramp and colour field",
            boxes() == (theme.active_theme(), theme.active_ramp(),
                         win.engine.color_count_key()),
            "boxes=%s" % (boxes(),))

        # ---- the depth buffer must have room for the cloud -----------------
        # Vispy's default depth_value of 1e6 spreads 24 bits across a range a
        # million times wider than this scene, which left the whole cloud ten
        # distinguishable depth levels: points that shared a level were ordered
        # by nothing at all, so which one covered which changed with the
        # pointing direction. What is asserted is the measured consequence --
        # how many levels the cloud's own NDC z span buys -- not the constant,
        # because the constant is only worth what it does to the projection.
        import numpy as _np
        _pos = win.canvas._norm(win.engine.coordinates())
        _cam = win.canvas.camera
        _t = win.canvas._render_transform()
        _mat = win.canvas._render_matrix(_t, _pos)
        _hom = _np.ones((len(_pos), 4))
        _hom[:, :3] = _pos
        _clip = _hom @ _mat
        _z = (_clip[:, :3] / _clip[:, 3:4])[:, 2]
        _levels = (_z.max() - _z.min()) / 2.0 * 2 ** 24
        chk("the depth buffer can order the point cloud",
            _levels > 10000.0 and bool((_z >= -1.0).all() and (_z <= 1.0).all()),
            "depth levels=%.0f points-in-frustum=%d/%d"
            % (_levels, int(((_z >= -1.0) & (_z <= 1.0)).sum()), len(_z)))

        # ---- choosing a theme re-skins the window and saves the session ----
        candidate = "light"          # a theme whose panel differs from dark
        override = "viridis"         # a ramp, whatever the theme's own is
        old_sheet = app.styleSheet()
        win.theme_combo.setCurrentIndex(win.theme_combo.findData(candidate))
        app.processEvents()
        chk("choosing a theme switches the active theme",
            theme.active_theme() == candidate,
            "active=%s want=%s" % (theme.active_theme(), candidate))
        chk("choosing a theme loads a different QSS stylesheet",
            app.styleSheet() != old_sheet
            and "246,248,252" in app.styleSheet(),
            "old_len=%d new_len=%d" % (len(old_sheet), len(app.styleSheet())))
        rgb = [round(v * 255) for v in theme.parse_color(
            theme.chrome_colors(candidate)["background"])[:3]]
        bar_c = win.bar.palette().window().color()
        bar_rgb = (bar_c.red(), bar_c.green(), bar_c.blue())
        chk("switching theme repaints the action bar chrome",
            list(bar_rgb) == rgb,
            "bar=%s want=%s" % (bar_rgb, rgb))
        # A theme names its own ramp, so a fresh pick keeps that one, not a
        # leftover override.
        want_saved = (candidate, theme.active_ramp())
        chk("choosing a theme saves the session",
            _saved() == want_saved, "saved=%s want=%s" % (_saved(), want_saved))

        # ---- a ramp pick repaints and overrides the theme's own ramp --------
        # The regression this guards: once the ramp only reached the scene when
        # some unrelated control (point size) called refresh.
        repaints = []

        def _spy(text):
            repaints.append(text)

        orig_repaint = win.canvas.repaint_colors
        win.canvas.repaint_colors = _spy
        try:
            win.ramp_combo.setCurrentIndex(win.ramp_combo.findData(override))
            app.processEvents()
        finally:
            win.canvas.repaint_colors = orig_repaint
        chk("choosing a ramp repaints the scene at once",
            theme.active_ramp() == override and len(repaints) == 1,
            "ramp=%s repaints=%d" % (theme.active_ramp(), len(repaints)))
        chk("the saved session names the override ramp",
            _saved() == (candidate, theme.active_ramp()),
            "saved=%s" % (_saved(),))

        # ---- the colour-by box repaints with another field, without filtering
        repaints.clear()
        win.canvas.repaint_colors = _spy
        epoch = win.engine._rule_epoch
        focus = int(win.engine.focus_mask().sum())
        low = win.colour_combo.findData("omega")
        try:
            win.colour_combo.setCurrentIndex(low)
            app.processEvents()
        finally:
            win.canvas.repaint_colors = orig_repaint
        chk("the colour-by box switches the field the ramp encodes",
            win.engine.color_count_key() == "omega"
            and int(win.engine.focus_mask().sum()) == focus
            and win.engine._rule_epoch == epoch
            and len(repaints) == 1,
            "key=%s focus=%d epoch=%d repaints=%d"
            % (win.engine.color_count_key(), focus, epoch, len(repaints)))

        # ---- the colour-by list tracks user dataset columns ----------------
        # The regression this guards: a numeric dataset column never reached the
        # box, so the ramp could not encode it -- and the box listed a narrower
        # set than the axis picker, which offers the very same columns.
        import numpy as np
        n_vals = np.asarray(win.engine.n, dtype=np.int64)
        win.engine.set_dataset_columns(
            "probe", n_vals, {"probe_col": (n_vals % 7).astype(np.float64)})
        win._sync_field_combos()
        axis_fields = set(win.engine.numeric_axis_fields())
        colour_items = {win.colour_combo.itemData(i)
                        for i in range(win.colour_combo.count())}
        chk("a dataset column reaches the colour-by box",
            win.colour_combo.findData("probe_col") >= 0,
            "items=%s" % sorted(colour_items))
        chk("the colour-by box lists every field the axis picker allows",
            colour_items == axis_fields,
            "colour-only=%s axis-only=%s"
            % (sorted(colour_items - axis_fields),
               sorted(axis_fields - colour_items)))
        win.engine.set_color_count("probe_col")
        win.engine.remove_dataset("probe")
        win._sync_field_combos()
        chk("a removed colour field falls back to Omega",
            win.engine.color_count_key() == "Omega"
            and win.colour_combo.currentData() == "Omega",
            "key=%s" % win.engine.color_count_key())

        # ---- computed fields: an expression can become a column ------------
        win.engine.register_computed("probe_sum", "M1 + K", persist=False)
        win._sync_field_combos()
        chk("a computed field reaches the axis and colour pickers",
            win.colour_combo.findData("probe_sum") >= 0
            and "probe_sum" in win.engine.numeric_axis_fields(),
            "fields=%s" % sorted(win.engine.computed_field_names()))
        refused = False
        try:
            win.engine.register_computed("K", "K", persist=False)
        except ValueError:
            refused = True
        chk("a computed field may not take a carrier field name", refused)

        # ---- the field list, and the ✕ that was missing ---------------------
        # A computed field could be added from the UI and not removed from
        # anywhere in it: remove_computed had no caller but the suite, and it
        # persists, so a field added by mistake returned on every launch. This
        # goes through the row's button rather than the engine, which is what
        # the engine call a few lines above stood in for without ever running.
        #
        # The ✕ persists, and persisting writes the whole in-memory set -- so
        # probe_sum, registered with persist=False above, would be captured and
        # then loaded on the next run, where re-registering it fails. The
        # settings file is therefore put back exactly as it was found.
        from app.data import settings_store as _settings_store
        _settings_path = _settings_store.SETTINGS_PATH
        _settings_before = (_settings_path.read_bytes()
                            if _settings_path.exists() else None)
        try:
            win.engine.register_computed("probe_gone", "M1 + K", persist=False)
            win.sidebar.refresh_computed_rows()
            app.processEvents()
            row = win.sidebar.field_rows.get("probe_gone")
            chk("a computed field appears in the list with a way out",
                row is not None and row["rm"].isEnabled(),
                "rows=%s" % sorted(win.sidebar.field_rows))
            if row is not None:
                from PySide6.QtWidgets import QMessageBox
                real_q = QMessageBox.question
                QMessageBox.question = staticmethod(
                    lambda *_a, **_k: QMessageBox.Yes)
                try:
                    row["rm"].click()
                    app.processEvents()
                finally:
                    QMessageBox.question = real_q
            chk("clicking the ✕ drops the field, its row and its picker entry",
                "probe_gone" not in win.engine.computed_fields
                and "probe_gone" not in win.engine.computed_exprs
                and "probe_gone" not in win.sidebar.field_rows
                and win.colour_combo.findData("probe_gone") < 0,
                "engine=%s exprs=%s rows=%s combo=%d"
                % ("probe_gone" in win.engine.computed_fields,
                   "probe_gone" in win.engine.computed_exprs,
                   "probe_gone" in win.sidebar.field_rows,
                   win.colour_combo.findData("probe_gone")))
        finally:
            win.engine.remove_computed("probe_gone", persist=False)
            win.engine.remove_computed("probe_sum", persist=False)
            win.sidebar.refresh_computed_rows()
            if _settings_before is None:
                if _settings_path.exists():
                    _settings_path.unlink()
            else:
                _settings_path.write_bytes(_settings_before)

        win._sync_field_combos()
        chk("a removed computed field leaves the colour-by box",
            win.colour_combo.findData("probe_sum") < 0,
            "fields=%s" % sorted(win.engine.computed_field_names()))

        # ---- a write that fails is a write that failed -------------------
        # save_settings used to swallow the error, so the status bar said
        # "persisted" for a field that had never reached the disk and would be
        # gone on the next launch. With the store rigged to fail, the UI has to
        # say so -- and it still has to leave the field usable this session,
        # because that part did succeed.
        _real_save = _settings_store.save_settings

        def _boom(_s):
            raise _settings_store.PersistError("disk is full (rigged)")

        _settings_store.save_settings = _boom
        try:
            win.sidebar.field_name.setText("probe_unsaved")
            win.sidebar.field_expr.setText("M1 + K")
            win.sidebar._add_computed_field()
            app.processEvents()
            _status = win.sidebar.dat_status.text()
            chk("a failed write is reported, not called 'persisted'",
                "persisted" not in _status and "NOT saved" in _status,
                "status=%r" % _status)
            chk("a field whose write failed still works this session",
                "probe_unsaved" in win.engine.computed_fields,
                "fields=%s" % sorted(win.engine.computed_field_names()))
        finally:
            _settings_store.save_settings = _real_save
            # persist=False, and the file was already put back by the block
            # above, so this leaves nothing behind either way.
            win.engine.remove_computed("probe_unsaved", persist=False)
            win.sidebar.field_name.setText("")
            win.sidebar.field_expr.setText("")
            win.sidebar.refresh_computed_rows()
        win._sync_field_combos()

        # ---- materialising: a formula becomes a dataset file ---------------
        import shutil
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix="mat-"))
        try:
            from app.data.dataset_materializer import materialize
            from app.data.dataset_loader import (
                _dataset_n_max, configured_total_carrier_size)
            p = materialize(win.engine, "probe_mat", "Omega - omega",
                            directory=tmp, overwrite=True)
            total = configured_total_carrier_size()
            chk("materialising writes one dataset over the full total carrier",
                p.name == "probe_mat.csv" and _dataset_n_max(p) == total,
                "n_max=%s total=%s" % (_dataset_n_max(p), total))
            refused2 = False
            try:
                materialize(win.engine, "K", "K", directory=tmp, overwrite=True)
            except ValueError:
                refused2 = True
            chk("materialising refuses a carrier field name", refused2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

        # ---- the picker hides datasets built for another carrier size -------
        from app.data.dataset_loader import list_datasets
        matched = list_datasets(carrier_size=win.engine.n_max)
        unmatched = list_datasets(carrier_size=100_000_001)
        chk("the picker keeps a superset and hides a dataset too short",
            all(i.get("n_max") >= win.engine.n_max for i in matched)
            and not unmatched,
            "matched=%d unmatched=%d" % (len(matched), len(unmatched)))

        # ---- a theme dropped into the folder is found and labelled ----------
        # A theme is a {name}.qss plus its {name}.scene.json; the label and the
        # tooltip come from the scene's meta block, and Reload is the one path
        # that re-scans without a restart. The folder is swapped for a copy so
        # nothing is written to the shipped themes, and the copy carries the
        # real themes so re-applying the active one still resolves.
        import json as _json
        import shutil
        import tempfile
        from PySide6.QtCore import Qt
        _hold_dir = theme.THEMES_DIR
        _hold_active = theme.active_theme()
        with tempfile.TemporaryDirectory(prefix="themes-") as _td:
            _dir = Path(_td)
            for f in _hold_dir.glob("*"):
                shutil.copy(f, _dir / f.name)
            (_dir / "custom.qss").write_text(
                (_hold_dir / "dark.qss").read_text(encoding="utf-8"))
            _custom = _json.loads(
                (_hold_dir / "dark.scene.json").read_text(encoding="utf-8"))
            _custom["meta"] = {"label": "Custom",
                               "description": "A dropped-in theme.",
                               "author": "tester", "version": "1.0"}
            (_dir / "custom.scene.json").write_text(_json.dumps(_custom))
            (_dir / "half.qss").write_text("QWidget {}")
            theme.THEMES_DIR = _dir
            try:
                win.theme_reload_btn.click()
                app.processEvents()
                names = theme.names()
                idx = win.theme_combo.findData("custom")
                chk("a theme dropped in as a pair is found, a lone file is not",
                    "custom" in names and "half" not in names,
                    "names=%s" % names)
                chk("a discovered theme shows the meta label and description",
                    idx >= 0
                    and win.theme_combo.itemText(idx) == "Custom"
                    and win.theme_combo.itemData(idx, Qt.ToolTipRole)
                    == "A dropped-in theme.",
                    "label=%s tip=%s"
                    % (win.theme_combo.itemText(idx) if idx >= 0 else None,
                       win.theme_combo.itemData(idx, Qt.ToolTipRole)
                       if idx >= 0 else None))
            finally:
                theme.THEMES_DIR = _hold_dir
                theme.reload()
                if _hold_active in theme.names():
                    theme.set_active_theme(_hold_active)
                win._rebuild_theme_combo()
    finally:
        # Always land back on dark + its ramp + the field we started with:
        # nothing after this suite may sit in a light skin or a switched field.
        win.set_theme(old_theme, ramp=old_ramp)
        if old_colour in win.engine.color_fields():
            win.engine.set_color_count(old_colour)
            win._sync_theme_controls()


def _saved():
    from app.data import session_store
    from app.ui import theme

    doc = session_store.load_session() or {}
    return doc.get("theme"), doc.get("ramp")