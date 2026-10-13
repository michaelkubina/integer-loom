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

    old_theme = theme.active().name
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
            boxes() == (theme.active().name, theme.active_ramp(),
                         win.engine.color_count_key()),
            "boxes=%s" % (boxes(),))

        # ---- choosing a theme re-skins the window and saves the session ----
        old_tint = w.UI_PANEL_BG
        candidate = "light"          # a theme whose panel differs from dark
        override = "viridis"         # a ramp, whatever the theme's own is
        win.theme_combo.setCurrentIndex(win.theme_combo.findData(candidate))
        app.processEvents()
        chk("choosing a theme switches the active theme",
            theme.active().name == candidate,
            "active=%s want=%s" % (theme.active().name, candidate))
        chk("choosing a theme re-skins the chrome globals",
            w.UI_PANEL_BG == theme.active().panel_bg
            and w.UI_PANEL_BG != old_tint,
            "panel=%s old=%s" % (w.UI_PANEL_BG, old_tint))
        # The action bar used to carry its own per-frame stylesheet with the
        # colours baked in, so it went stale on a switch. Now the fill resolves
        # from the app sheet, so the rendered palette must follow the theme.
        rgb = [round(v * 255) for v in theme.parse_color(theme.active().panel_bg)[:3]]
        bar_c = win.bar.palette().window().color()
        bar_rgb = (bar_c.red(), bar_c.green(), bar_c.blue())
        chk("switching theme repaints the action bar chrome",
            list(bar_rgb) == rgb,
            "bar=%s want=%s" % (bar_rgb, rgb))
        # A theme names its own ramp, so a fresh pick keeps that one, not a
        # leftover override.
        want = (candidate, theme.active_ramp())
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
        win.engine.remove_computed("probe_sum", persist=False)
        win._sync_field_combos()
        chk("a removed computed field leaves the colour-by box",
            win.colour_combo.findData("probe_sum") < 0,
            "fields=%s" % sorted(win.engine.computed_field_names()))

        # ---- materialising: a formula becomes a dataset file ---------------
        import shutil
        import tempfile
        tmp = Path(tempfile.mkdtemp(prefix="mat-"))
        try:
            from app.data.dataset_materializer import materialize
            from app.data.dataset_loader import _dataset_n_max
            p = materialize(win.engine, "probe_mat", "Omega - omega",
                            directory=tmp, overwrite=True)
            chk("materialising an expression writes a size-matching dataset",
                p.name == "probe_mat.csv" and _dataset_n_max(p) == win.engine.n_max,
                "n_max=%s" % _dataset_n_max(p))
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
        unmatched = list_datasets(carrier_size=8899)
        chk("the picker hides datasets for another carrier size",
            all(i.get("n_max") == win.engine.n_max for i in matched)
            and not unmatched,
            "matched=%d unmatched=%d" % (len(matched), len(unmatched)))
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