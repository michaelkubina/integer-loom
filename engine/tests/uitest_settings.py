"""UI checks: the appearance controls in the action bar.

Themes and ramps are data (app/ui/theme.py), so what is asserted here is the
surface around it: the theme and ramp boxes live in the bar's middle area,
they point at the theme and ramp actually in use, and choosing either one
re-skins the window, repaints the scene and writes the session. The colour-by
box does the same for the field the ramp encodes. The suite always restores
the dark theme, its ramp and Omega, so a later suite never runs against a skin
it did not ask for.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    from app.ui import theme
    from PySide6.QtWidgets import QWidget
    import app.ui.window as w

    old_theme = theme.active().name
    old_ramp = theme.active_ramp().name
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
            boxes() == (theme.active().name, theme.active_ramp().name,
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
        # A theme names its own ramp, so a fresh pick keeps that one, not a
        # leftover override.
        want = (candidate, theme.get(candidate).colorramp)
        chk("choosing a theme saves the session",
            _saved() == want, "saved=%s want=%s" % (_saved(), want))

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
            theme.active_ramp().name == override and len(repaints) == 1,
            "ramp=%s repaints=%d" % (theme.active_ramp().name, len(repaints)))
        chk("the saved session names the override ramp",
            _saved() == (candidate, override),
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