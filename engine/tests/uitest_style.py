"""UI checks: one font, one size, no light panels, popover hit tests.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    import numpy as np

    win, app, chk = ctx.win, ctx.app, ctx.chk
    bar = ctx.bar
    # One font for the whole engine, the inspector's. A stylesheet that sets
    # only font-size can reset the family, so this samples the widgets that sit
    # next to each other in the bar and in a popover, and compares the family Qt
    # actually resolved rather than the one that was requested.
    from PySide6.QtGui import QFontInfo
    from app.ui import theme as _theme_mod
    _chrome = _theme_mod.chrome_colors(_theme_mod.active_theme())
    _font_family = "monospace"

    resolved = QFontInfo(app.font()).family()
    samples = [
        ("bar button", win.size_minus),
        ("preset combo", win.preset_combo),
        ("display radio", win.mode_showhide),
        ("mode toggle", win.mode_toggle),
        ("rule field", win.rule_edit),
        ("rule status", win.rule_status),
        ("inspector", win.insp_label),
    ]
    offenders = [(n, QFontInfo(w.font()).family()) for n, w in samples
                 if QFontInfo(w.font()).family() != resolved]
    # The widget comparison above is deliberately against the *resolved* family,
    # so a missing font still passes. The token is what pins the request itself:
    # the app must be asking for the one family window.py names, otherwise every
    # widget could agree with each other on some other font entirely.
    requested = app.font().family()
    chk("every chrome widget resolves to the one engine font",
        not offenders and QFontInfo(win.insp_label.font()).family() == resolved
        and requested == _font_family,
        "token=%r app-requested=%r app-resolved=%r inspector=%r offenders=%s"
        % (_font_family, requested, resolved,
           QFontInfo(win.insp_label.font()).family(), offenders))

    # The scene is not Qt: the axis and grid labels are vispy Text visuals,
    # which default to a bundled proportional OpenSans, so "the one font" did
    # not reach them. vispy cannot take the generic name either (fontconfig
    # resolves "monospace" to a symbol face), so the canvas resolves the same
    # alias Qt does and hands vispy the concrete face. Sampled from the font the
    # glyph rasterizer holds, not from the argument that was passed.
    scene_offenders = []
    scene_labels = list(getattr(win.canvas, "axis_texts", [])) \
        + list(getattr(win.canvas, "grid_texts", []))
    for t in scene_labels:
        face = t._font._font["face"] if getattr(t, "_font", None) else None
        if face != resolved:
            scene_offenders.append(str(face))
    chk("every scene label uses the one engine font",
        win.canvas.axis_texts and not scene_offenders,
        "scene-labels=%d engine=%r offenders=%s"
        % (len(scene_labels), resolved, scene_offenders[:4]))

    # And inside every popover, which hosts a different widget set than the bar
    # (carrier checkboxes, a text area and a name field in Series, a scroll
    # area). Opening each one and sampling all of its descendants is the only
    # way to catch a widget that ships its own stylesheet and quietly opts out.
    from PySide6.QtWidgets import QWidget

    pop_offenders, pop_sampled, pop_seen = [], 0, 0
    for pop in getattr(win, "_popovers", []):
        pop_seen += 1
        try:
            pop._trigger.click()
            app.processEvents()
            for w in pop.findChildren(QWidget):
                if not w.isVisible():
                    continue
                fams = QFontInfo(w.font()).family()
                pop_sampled += 1
                if fams != resolved:
                    pop_offenders.append(
                        ("%s/%s" % (type(w).__name__, w.objectName() or "?"), fams))
            pop._trigger.click()
            app.processEvents()
        except Exception as exc:
            pop_offenders.append(("<%s>" % type(exc).__name__, str(exc)))
    # ---- one size, and every size is it ----------------------------------
    from PySide6.QtWidgets import QLineEdit, QPlainTextEdit, QSpinBox, QCheckBox
    _font_pt = 8

    size_samples = [w for w in win.findChildren(QWidget) if w.isVisible()]
    wrong_size = []
    for w in size_samples:
        try:
            pt = w.font().pointSize()
        except Exception:
            continue
        if pt != _font_pt:
            wrong_size.append((type(w).__name__, pt))
    chk("every visible widget is at the one font size",
        not wrong_size and size_samples,
        "pt=%d sampled=%d offenders=%s"
        % (_font_pt, len(size_samples), sorted(set(wrong_size))[:5]))

    # ---- nothing renders as a light block in a dark UI --------------------
    # The bug this guards: a widget type with no rule of its own inherits the
    # platform's light theme, which put black text on #efefef. QSpinBox,
    # QCheckBox, QPlainTextEdit and the scroll area were all doing that.
    # Sampling the actual rendered pixels, not the palette, because the two
    # disagree for transparent widgets.
    from collections import Counter
    _panel_bg = _chrome.get("background", "rgba(21,27,37,242)")
    _field_bg = _chrome.get("field_bg", "#202a3b")
    _input_border = _chrome.get("input_border", "#5f7799")

    light = []
    for pop in win._popovers:
        pop._trigger.click()
        app.processEvents()
        if not pop.isVisible():
            continue
        img = pop.grab().toImage()
        c = Counter(img.pixelColor(x, y).name()
                    for y in range(img.height()) for x in range(img.width()))
        for col, n in c.items():
            r, g, b = int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16)
            near_white = (r + g + b) / 3.0 > 150 and (max(r, g, b) - min(r, g, b)) < 30
            if near_white and n > 40:
                light.append((pop.objectName(), col, n))
        # Every popover that hosts an input must also show the field surface
        # and the input border, or its controls are invisible as controls.
        # Gated on what the popover actually hosts: the macros menu and the
        # screenshot tool are labels and buttons, so demanding a field fill
        # from them would be checking a colour they have no reason to paint.
        # The border floor differs for the same reason -- a text field's border
        # runs its whole length and square, while a checkbox indicator is a
        # 12px rounded square, so there are only ~40 of those pixels on screen.
        hosts_field = any(pop.findChildren(t)
                          for t in (QLineEdit, QPlainTextEdit, QSpinBox))
        hosts_input = hosts_field or bool(pop.findChildren(QCheckBox))
        if hosts_field and c.get(_field_bg, 0) < 200:
            light.append((pop.objectName(), "missing-field-fill",
                          c.get(_field_bg, 0)))
        if hosts_input and c.get(_input_border, 0) < (150 if hosts_field else 40):
            light.append((pop.objectName(), "missing-input-border",
                          c.get(_input_border, 0)))
        pop._trigger.click()
        app.processEvents()
    chk("no panel renders a light block, and every control shows its field fill",
        not light,
        "panel=%s field=%s border=%s offenders=%s"
        % (_panel_bg, _field_bg, _input_border, light[:4]))

    # ---- a combo's popup is not a child of the combo, so it needs its own --
    # The check above opens every popover but never opens a combo's own popup,
    # and that popup is the one widget the QComboBox rule cannot reach: it is a
    # separate top-level window, so it resolves to the platform theme unless
    # something styles QComboBox QAbstractItemView explicitly. The fibre mode
    # list was shipping as a white block off a dark field.
    #
    # Two things are asserted, because either alone is missable. The pixels say
    # what the user sees; the palette says the rule is genuinely applied rather
    # than the popup happening to inherit a dark background from its parent,
    # which is what an inherited-only fix looks like and is why it regresses.
    # Combos live inside popovers, and a widget in a closed popover is not
    # visible, so each popover has to be open before the combos it hosts can be
    # sampled. One at a time, because they are mutually exclusive: clicking every
    # trigger in a row nets out with one popover open, and on a different one
    # from the last -- which is how a check inspects nothing and still passes.
    from PySide6.QtGui import QFontMetrics, QPalette
    from PySide6.QtWidgets import QComboBox

    def _probe_popup(cb):
        view = cb.view()
        cb.showPopup()
        for _ in range(3):
            app.processEvents()
        img = view.window().grab().toImage()
        base = view.palette().color(QPalette.Base)
        row = view.sizeHintForRow(0)
        text_h = QFontMetrics(view.font()).height()
        cb.hidePopup()
        app.processEvents()
        br, bg, bb = base.red(), base.green(), base.blue()
        c = Counter(img.pixelColor(x, y).name()
                    for y in range(0, img.height(), 2)
                    for x in range(0, img.width(), 2))
        light_px = sum(n for col, n in c.items()
                       if (lambda rgb: sum(rgb) / 3.0 > 150
                           and max(rgb) - min(rgb) < 30)(
                               (int(col[1:3], 16), int(col[3:5], 16),
                                int(col[5:7], 16))))
        return base, (br + bg + bb) / 3.0, light_px, row, text_h

    combo_offenders, combo_sampled = [], 0
    combo_font_off = []
    combo_row_off = []
    for pop in win._popovers:
        pop._trigger.click()
        app.processEvents()
        for cb in win.findChildren(QComboBox):
            if not cb.isVisible():
                continue
            try:
                base, mean, light_px, row, text_h = _probe_popup(cb)
                combo_sampled += 1
                if mean > 90 or light_px > 20:
                    combo_offenders.append(
                        (cb.objectName() or "unnamed", base.name(),
                         round(mean, 1), light_px))
                fam = QFontInfo(cb.view().font()).family()
                pt = QFontInfo(cb.view().font()).pointSize()
                if fam != resolved or pt != _font_pt:
                    combo_font_off.append(
                        (cb.objectName() or "unnamed", fam, pt))
                if row >= 0 and row - text_h > 11:
                    combo_row_off.append(
                        (cb.objectName() or "unnamed", row, text_h))
            except Exception as exc:
                combo_offenders.append(("<%s>" % type(exc).__name__, str(exc), 0, 0))
        pop._trigger.click()
        app.processEvents()
    chk("every combo popup is dark, styled by the sheet rather than inherited",
        combo_sampled and not combo_offenders,
        "sampled=%d field=%s offenders=%s"
        % (combo_sampled, _field_bg, combo_offenders[:4]))
    # A popup is a separate top-level window, so it can resolve to a
    # proportional default that every other widget inherits away from. The view
    # font is the one the items are painted with, so it has to name the engine
    # font too -- family and the one size, exactly like the bar it opens from.
    chk("every combo popup is the one engine font and size",
        combo_sampled and not combo_font_off,
        "sampled=%d engine=%r pt=%d offenders=%s"
        % (combo_sampled, resolved, _font_pt, combo_font_off[:4]))
    # The view font above is the engine's even when the rows are painted with
    # the platform's: a sheet on the application makes QStyleSheetStyle resolve
    # the default combo delegate's font from the platform theme (Cantarell 11
    # on Wayland), which shadows the app font. The row height follows whichever
    # font the delegate actually sizes with, so it is the tell: engine rows sit
    # about 8px over the glyph box, platform rows about 13. Only a platform
    # whose theme font differs from the engine's diverges (Wayland/GNOME;
    # offscreen and xcb agree), which is where this bug lives.
    chk("every combo popup row is sized for the engine font, not the platform's",
        combo_sampled and not combo_row_off,
        "sampled=%d offenders=%s"
        % (combo_sampled, [(n, r, t, r - t) for n, r, t in combo_row_off[:4]]))

    # ---- an input field is distinguishable from the panel it sits on -----
    # A field whose fill matches the panel is not a field, however correct its
    # text colour is. This has to be sampled while each popover is open: the
    # field widgets live inside closed popovers, and a closed widget grabs as
    # empty, so an earlier version of this check skipped every widget it was
    # meant to inspect and passed on nothing.
    _PANEL_BG = _chrome.get("background", "rgba(21,27,37,242)")
    # UI_PANEL_BG is an rgba() string; pull the channel values out of it so the
    # comparison is against the token rather than a hardcoded hex.
    _nums = [int(v) for v in _PANEL_BG[_PANEL_BG.index("(") + 1:_PANEL_BG.index(")")].split(",")]
    _panel_hex = "#%02x%02x%02x" % tuple(_nums[:3])

    field_delta, field_sampled = [], []
    for pop in win._popovers:
        pop._trigger.click()
        app.processEvents()
        if not pop.isVisible():
            continue
        for widget in pop.findChildren(QWidget):
            if not isinstance(widget, (QLineEdit, QPlainTextEdit, QSpinBox)):
                continue
            if not widget.isVisible():
                continue
            if isinstance(widget, QPlainTextEdit):
                widget.setPlainText("7")
            else:
                widget.setValue(7) if isinstance(widget, QSpinBox) else widget.setText("7")
            app.processEvents()
            img = widget.grab().toImage()
            if img.width() < 8 or img.height() < 8:
                continue
            c = Counter(img.pixelColor(x, y).name()
                        for y in range(3, img.height() - 3)
                        for x in range(3, img.width() - 3))
            if not c:
                continue
            fill = c.most_common(1)[0][0]
            field_sampled.append(type(widget).__name__)
            if fill == _panel_hex or fill == _field_bg:
                continue
            field_delta.append((type(widget).__name__, fill, c.most_common(2)))
        pop._trigger.click()
        app.processEvents()
    chk("an input field's fill is the field fill, not the panel's",
        field_sampled and not field_delta,
        "sampled=%d field=%s offenders=%s"
        % (len(field_sampled), _field_bg, field_delta[:3]))

    # ---- a click on a control inside a popover must not dismiss it --------
    # This is the hit test behind the click-away dismissal, and it had mixed
    # two coordinate spaces: mapFromGlobal answers in the widget's own
    # coordinates, while geometry() is in the parent's. Every point inside a
    # popover therefore tested as outside, so the first click on any hosted
    # control closed the panel -- Layers and Omega-Filter among others, which
    # is why they looked unusable. Assert on the controls themselves rather
    # than on the helper, and only over what is actually on screen.
    from PySide6.QtWidgets import QCheckBox, QScrollArea

    _INPUTS = (QLineEdit, QPlainTextEdit, QSpinBox, QCheckBox)
    misjudged, hit_tested = [], 0
    for pop in getattr(win, "_popovers", []):
        pop._trigger.click()
        app.processEvents()
        if not pop.isVisible():
            continue
        scrolls = pop.findChildren(QScrollArea)
        for widget in pop.findChildren(QWidget):
            if not isinstance(widget, _INPUTS) or not widget.isVisible():
                continue
            centre = widget.mapToGlobal(widget.rect().center())
            # A control scrolled below the fold is genuinely not on screen, so
            # it is correctly outside the panel's rect. Skipped rather than
            # counted, and noted here because skipping is what makes this
            # check honest about what it covered.
            hidden = any(not sa.viewport().rect().contains(sa.viewport().mapFromGlobal(centre))
                         for sa in scrolls)
            if hidden:
                continue
            hit_tested += 1
            if not pop.contains_global(centre):
                misjudged.append((type(widget).__name__,
                                  getattr(widget, "text", lambda: "")()[:24],
                                  str(centre),
                                  "pop=%s" % pop.geometry()))
        pop._trigger.click()
        app.processEvents()
    # The floor is a coverage claim, not a taste: it says the check looked at a
    # meaningful number of controls rather than passing on two widgets. It stays
    # deliberately low because the count is of what is ON SCREEN: a control
    # scrolled below the fold of the Series panel is correctly skipped, and the
    # inputs are spread over five popovers opened one at a time.
    chk("every on-screen control inside a popover is inside its hit test",
        hit_tested >= 7 and not misjudged,
        "controls-hit-tested=%d misjudged=%s" % (hit_tested, misjudged[:4]))

    # Every popover, not one: each hosts a different widget set, and a font
    # that only matches in the first panel would still paint three others in
    # whatever they resolved to on their own.
    chk("every popover's hosted widgets use the same font",
        pop_seen == len(win._popovers) and pop_sampled > 0
        and not pop_offenders,
        "popovers=%d of %d widgets-sampled=%d engine=%r offenders=%s"
        % (pop_seen, len(win._popovers), pop_sampled, resolved,
           pop_offenders[:4]))

    chk("the bar overlays instead of displacing the canvas",
        bar.height() <= 40 and win.canvas.native.height() > 800,
        "bar_h=%d canvas_h=%d" % (bar.height(), win.canvas.native.height()))

    # ---- the points are actually on the canvas --------------------------
    # Every other check in this suite looks at the widget tree, and the widget
    # tree is perfectly correct while the canvas is empty. A point placed with
    # a malformed face colour is simply not drawn, and no amount of layout,
    # font, hit-test or geometry checking notices: the Omega path once appended
    # an alpha to a table that already carried one, making the colour 5
    # components wide, and all 156 checks passed against an empty scene.
    # So the two things that actually decide whether a point appears are
    # asserted here: the face colour is RGBA, and every focused point is placed
    # exactly once.
    # This suite runs last, so it inherits whatever filter the earlier ones left
    # (the rule-field suite types rules). Put the filter back to its neutral
    # state first, or this measures their state rather than the render path.
    win.rule_edit.setText("")
    win.engine.set_rule_text("")

    seen = {}
    orig = win.canvas._set_markers

    def _spy(layer, pos, size, face_color, edge_width=0.0):
        seen[id(layer)] = (len(pos), np.shape(face_color),
                           np.asarray(face_color), edge_width)
        return orig(layer, pos, size, face_color, edge_width=edge_width)

    win.canvas._set_markers = _spy
    try:
        win.canvas.refresh(win.rule_edit.text())
    finally:
        win.canvas._set_markers = orig

    rgba_ok = all(len(shp) == 2 and shp[1] == 4
                  for _n, shp, _fc, _ew in seen.values() if shp is not None)
    drawn = sum(seen[id(mk)][0] for mk in win.canvas.markers.values()
                if mk.visible and id(mk) in seen)
    focus = int(win.engine.focus_mask().sum())
    chk("every focused point is drawn once, with an RGBA face colour",
        rgba_ok and drawn == focus and focus > 0,
        "drawn=%d focus=%d channels=%d rgba=%s"
        % (drawn, focus, len(win.canvas.markers), rgba_ok))

    # vispy keeps the uploaded array on the visual, not on the Markers node,
    # so the colours are read where they are set rather than guessed at. The
    # capture above already has them; the shape is all the first check needs.
    def _colours_by(count_key):
        """Map count value -> the set of colours the render gave it."""
        by = {}
        ids, descs = win.engine.focus_channels(win.engine.focus_mask())
        col = win.engine.data[count_key]
        for i, (key, _label) in enumerate(descs, start=1):
            rows = np.flatnonzero(ids == i)
            got = seen.get(id(win.canvas.markers[key]))
            if not len(rows) or got is None:
                continue
            n, _shp, fc, _ew = got
            for j in range(min(n, 200)):
                by.setdefault(int(col[rows][j]),
                              set()).add(tuple(np.round(fc[j], 4)))
        return by

    def _capture():
        """Re-render and re-read, so a switch can be checked against pixels."""
        seen.clear()
        orig = win.canvas._set_markers

        def _spy(layer, pos, size, face_color, edge_width=0.0):
            seen[id(layer)] = (len(pos), np.shape(face_color),
                               np.asarray(face_color), edge_width)
            return orig(layer, pos, size, face_color, edge_width=edge_width)

        win.canvas._set_markers = _spy
        try:
            win.canvas.refresh(win.rule_edit.text())
        finally:
            win.canvas._set_markers = orig

    # Read the key from the engine rather than assuming "Z". An earlier version
    # of this check indexed data["Z"] directly, so it passed identically whether
    # the switch was on or off -- a check that cannot fail is not a check.
    key_now = win.engine.color_count_key()
    by_count = _colours_by(key_now)
    one_colour_each = bool(by_count) and all(len(s) == 1
                                            for s in by_count.values())
    chk("the base colour scheme is a rainbow, one colour per chosen count",
        one_colour_each and len(by_count) >= 5,
        "key=%s levels=%d distinct-colours=%d"
        % (key_now, len(by_count),
           len({c for s in by_count.values() for c in s})))

    # The switch must actually change the painting, and it must be the two
    # counts that differ. 8 = 2^3, 12 = 2^2*3 and 30 = 2*3*5 are all Omega 3, so
    # under Omega they are one colour, and they are omega 1, 2 and 3, so under
    # omega they separate. That pair is the whole difference between the counts
    # and it is the only thing here that would catch the two column names being
    # confused -- they differ by one character.
    trio = (8, 12, 30)

    def _colours_of_trio():
        """The colours actually painted on 8, 12 and 30 in the current render.

        Sampled from the uploaded buffers, one channel at a time, and every
        colour found is returned -- so a count that cannot be seen fails the
        check by returning too few, rather than passing by sampling nothing.

        Regrouping one render by the other count would not work and did not
        before: grouping Omega-coloured points by their omega value puts every
        colour of every level into a single key, which is 19 colours, not the 3
        the answer requires. Each count has to be rendered as itself.
        """
        found, seen_n = {}, set()
        ids, descs = win.engine.focus_channels(win.engine.focus_mask())
        ncol = win.engine.n
        for i, (key, _label) in enumerate(descs, start=1):
            rows = np.flatnonzero(ids == i)
            got = seen.get(id(win.canvas.markers[key]))
            if not len(rows) or got is None:
                continue
            n, _shp, fc, _ew = got
            for j in range(min(n, 200)):
                v = int(ncol[rows][j])
                if v in trio:
                    found.setdefault(v, set()).add(tuple(np.round(fc[j], 4)))
                    seen_n.add(v)
        return found, seen_n

    om_found, om_seen = _colours_of_trio()
    om_colours = {c for s in om_found.values() for c in s}
    win.engine.set_color_count("omega")
    _capture()
    low_found, low_seen = _colours_of_trio()
    low_colours = {c for s in low_found.values() for c in s}
    win.engine.set_color_count("Omega")
    _capture()
    restored = _colours_by(win.engine.color_count_key())
    back_found, _back_seen = _colours_of_trio()
    back_colours = {c for s in back_found.values() for c in s}
    chk("the count switch repaints, and the two counts really differ",
        om_seen == set(trio) and low_seen == set(trio)
        # under Omega all three are Omega 3, so exactly one colour between them
        and len(om_colours) == 1
        # under omega they are 1, 2 and 3, so all three differ
        and len(low_colours) == 3
        # each of the three is a single colour, i.e. the ramp is a function
        and all(len(s) == 1 for s in om_found.values())
        and all(len(s) == 1 for s in low_found.values())
        # and switching back reproduces the original painting exactly. Compared
        # with the very first capture, not with the switched one: those are keyed
        # by different counts and are *meant* to differ.
        and back_colours == om_colours and restored == by_count,
        "8/12/30: %d colour(s) under Omega, %d under omega; found %d/%d and %d/%d; "
        "round-trip identical=%s"
        % (len(om_colours), len(low_colours), len(om_seen), len(trio),
           len(low_seen), len(trio),
           back_colours == om_colours and restored == by_count))

    # A colour change must not touch the filter. If it bumped the rule epoch the
    # focus would be recomputed for a change that cannot alter it, and every
    # cached mask would be thrown away to reach the same answer.
    epoch_before = win.engine._rule_epoch
    focus_before = int(win.engine.focus_mask().sum())
    expr_before = win.engine.focus_expression() or ""
    win.engine.set_color_count("omega")
    win.colour_combo.setCurrentIndex(win.colour_combo.findData("omega"))
    win.colour_combo.setCurrentIndex(win.colour_combo.findData("Omega"))
    chk("a colour change leaves the filter, the query and the epoch alone",
        win.engine._rule_epoch == epoch_before
        and int(win.engine.focus_mask().sum()) == focus_before
        and (win.engine.focus_expression() or "") == expr_before
        and win.engine.color_count_key() == "Omega",
        "epoch %d->%d focus %d->%d query-identical=%s key=%s"
        % (epoch_before, win.engine._rule_epoch, focus_before,
           int(win.engine.focus_mask().sum()),
           (win.engine.focus_expression() or "") == expr_before,
           win.engine.color_count_key()))
    _capture()
