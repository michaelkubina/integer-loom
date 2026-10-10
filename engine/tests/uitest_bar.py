"""UI checks: the action bar: presence, the view snaps, the mode toggle, and the
removed Pan/Reset/sidebar.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    bar, cell = ctx.bar, ctx.cell
    from uitest import _has_popover_ancestor
    from PySide6.QtWidgets import QGroupBox, QPushButton, QWidget
    from app.ui.window import VIEW_CUBE

    VIEW_CUBE_NAMES = tuple(VIEW_CUBE)
    # --- the action bar overlays the canvas instead of displacing it --------
    chk("action bar exists and is named",
        bar is not None and bar.objectName() == "actionBar",
        "name=%s" % bar.objectName())
    chk("bar shares the canvas grid cell", bar.parentWidget() is cell,
        "cell=%s" % cell.objectName() or "-")
    lay = cell.layout()
    item = lay.getItemPosition(lay.indexOf(bar)) if lay.indexOf(bar) >= 0 else None
    chk("bar spans the cell width, hugs the top",
        item is not None and item[2] == 1 and item[3] == 1,
        "row=%s col=%s rowspan=%s colspan=%s" % item if item else "not in layout")
    chk("bar is a thin strip, not a panel",
        bar.height() <= 40, "height=%dpx" % bar.height())

    # --- the camera snaps moved into the bar -------------------------------
    # Asserted as a descendant rather than a child: the snaps sit in the bar's
    # right-hand area with the mode toggle, so the parent is that area's frame.
    chk("view snaps now live inside the bar",
        win.cube is not None and bar.isAncestorOf(win.cube),
        "parent=%s" % (win.cube.parentWidget().objectName() or "-"))
    snap_btns = win.cube.findChildren(type(win.size_minus))
    chk("the view cluster is one button per plane, plus Default",
        [b.text() for b in snap_btns] == list(VIEW_CUBE_NAMES)
        and len(snap_btns) == 4,
        "buttons=%s" % [b.text() for b in snap_btns])
    # The names promise an axis pair, so hold the table to it: each button must
    # reach its declared (azimuth, elevation). A name that drifts from the
    # camera it drives is the defect this guards -- counting the buttons
    # cannot see it.
    aimed = []
    for btn, (name, (az, el)) in zip(snap_btns, VIEW_CUBE.items()):
        btn.click()
        app.processEvents()
        cam = win.canvas.camera
        got = (round(float(cam.azimuth), 6), round(float(cam.elevation), 6),
               round(float(cam.roll), 6))
        want = (round(float(az), 6), round(float(el), 6), 0.0)
        if got != want:
            aimed.append("%s->%s want %s" % (name, got, want))
    chk("every view button reaches its declared angle",
        not aimed, "off-target=%s" % aimed)

    # Removing Reset left the snap cluster as the only way out of a bad zoom,
    # so that is the property worth pinning: every one of the four re-fits the
    # scale, not just Default. The old Reset re-fitted too, and it was the only
    # button that did -- clicking a plane used to keep whatever zoom it was
    # left at, which is what made losing it a loss.
    fitted = []
    for btn in snap_btns:
        cam.scale_factor = 0.5 * float(cam.scale_factor)
        btn.click()
        app.processEvents()
        fitted.append(float(win.canvas.camera.scale_factor))
    chk("every view button re-fits the zoom, so the cluster replaces Reset",
        len(set(fitted)) == 1 and fitted[0] > 0
        and VIEW_CUBE[VIEW_CUBE_NAMES[3]][0] == -55.0,
        "scale after each button: %s (all equal=%s)"
        % (["%.6f" % v for v in fitted], len(set(fitted)) == 1))

    # --- the direct bar controls -------------------------------------------
    for cluster in (win.mode_cluster, win.display_cluster, win.nav_cluster):
        chk("%s sits in the bar, not the canvas layout" % cluster.objectName(),
            cluster.objectName() == "barCluster"
            and cell.layout().indexOf(cluster) == -1
            and win.bar_tools.isAncestorOf(cluster),
            "in bar_tools=%s" % win.bar_tools.isAncestorOf(cluster))
    chk("the bar still fits its contents on one line",
        win.bar.height() <= 40 and win.bar_tools.height() <= 26,
        "bar_h=%d tools_h=%d" % (win.bar.height(), win.bar_tools.height()))

    # --- the bar's three areas -------------------------------------------
    # Left the coordinate system, the middle the appearance, right the camera:
    # a control is found by what it acts on, not by where it happens to sit in
    # the sidebar's old order. Asserted on which area holds which cluster,
    # since the areas are the grouping the reader actually sees.
    areas = [w for w in win.bar_tools.findChildren(QWidget)
             if w.objectName() == "barArea"]
    tools = win.bar_tools.layout()
    row = []
    for i in range(tools.count()):
        w = tools.itemAt(i).widget()
        row.append(w.objectName() if w is not None else "")
    chk("the bar is three areas: coordinate system, appearance, camera",
        len(areas) == 3
        and all(a.isAncestorOf(c) for a, c in
                ((areas[0], win.mode_cluster), (areas[0], win.axis_cluster),
                 (areas[1], win.appearance_cluster),
                 (areas[1], win.size_cluster), (areas[1], win.display_cluster),
                 (areas[1], win.colour_cluster),
                 (areas[2], win.nav_cluster), (areas[2], win.cube)))
        and not areas[0].isAncestorOf(win.cube)
        and not areas[2].isAncestorOf(win.mode_cluster),
        "areas=%d row=%s" % (len(areas), row))
    chk("a divider separates each pair of areas",
        row.count("barDivider") == 2 and row[0] == "barArea"
        and row[-1] == "barArea",
        "row=%s" % row)

    # Switching mode from the bar must still reach the engine, and the bar
    # radios are the same objects _sync_preset_controls drives.
    win.mode_buttons[1].setChecked(True)
    app.processEvents()
    chk("a bar mode radio still switches the engine preset",
        win.engine.preset_idx == 1,
        "preset_idx=%d" % win.engine.preset_idx)
    win._apply_preset(0)
    app.processEvents()
    chk("the mode radio reflects a preset change made elsewhere",
        win.mode_buttons[0].isChecked() and win.engine.preset_idx == 0,
        "preset_idx=%d checked=%s"
        % (win.engine.preset_idx, win.mode_buttons[0].isChecked()))

    # The bar offers exactly the two surviving modes, Moment-Fibre first, and
    # there is no size-scale cluster beside it any more.
    chk("the bar offers two modes, Moment-Fibre first",
        len(win.mode_buttons) == 2
        and win.engine.preset_count() == 2
        and win.engine.preset_names() == ["Moment-Fibre", "Separation"]
        and win.engine.preset_labels_list()[0] == ("M1", "K(n)", "M2")
        and win.engine.preset_labels_list()[1] == ("ln n", "K(n)", "Omega"),
        "buttons=%d presets=%d names=%s first=%s second=%s"
        % (len(win.mode_buttons), win.engine.preset_count(),
           win.engine.preset_names(),
           list(win.engine.preset_labels_list()[0]),
           list(win.engine.preset_labels_list()[1])))

    # The buttons must show the coordinate system's name, not an index, and the
    # name must come from the engine so the bar and the prose cannot drift. An
    # index on the button makes the reader count to learn what they are looking
    # at. Asserted on the widget text, since that is the thing the user reads.
    chk("the mode buttons are labelled with the coordinate system's name",
        [b.text() for b in win.mode_buttons] == ["Moment-Fibre", "Separation"]
        and not any(b.text().strip().isdigit() for b in win.mode_buttons)
        and all(win.engine.preset_names()[i] in win.mode_buttons[i].text()
                for i in range(len(win.mode_buttons)))
        and all("axes:" in win.mode_buttons[i].toolTip()
                and win.engine.preset_labels_list()[i][0]
                in win.mode_buttons[i].toolTip()
                for i in range(len(win.mode_buttons))),
        "texts=%s tooltips=%s"
        % ([b.text() for b in win.mode_buttons],
           [b.toolTip().replace("\n", " ") for b in win.mode_buttons]))
    chk("the size-scale cluster and its radios are gone",
        not hasattr(win, "scale_cluster")
        and not hasattr(win, "x_lin")
        and not hasattr(win, "x_log")
        and not hasattr(win, "x_log10"),
        "scale_cluster=%s" % hasattr(win, "scale_cluster"))

    # Pan and Reset are gone, and the Fly toggle became the Regular/Free-Fly
    # mode toggle. Both removals are asserted as *absent* rather than merely
    # unused: a dead button in the bar is a promise with nothing behind it, and
    # "no longer connected" is invisible to a user and to a count of behaviour.
    bar_labels = [b.text() for b in win.bar.findChildren(QPushButton)]
    chk("the bar has no Pan toggle and no Reset",
        "Pan" not in bar_labels and "Reset" not in bar_labels
        and not hasattr(win, "pan_mode")
        and len(win.nav_cluster.findChildren(QPushButton)) == 1,
        "nav cluster holds %d button(s), bar labels include Pan=%s Reset=%s"
        % (len(win.nav_cluster.findChildren(QPushButton)),
           "Pan" in bar_labels, "Reset" in bar_labels))

    # The toggle names the mode that is LIVE, not the action, so it reads
    # "Regular" now and "Free-Fly" once the camera is flying. Checked state and
    # label have to agree: a checked button reading "Regular" would be two
    # sources of truth about one thing.
    from app.ui.window import VIEW_MODES
    chk("the mode toggle names the live mode at rest",
        win.mode_toggle.text() == VIEW_MODES[False][0]
        and win.mode_toggle.isChecked() is False
        and win.canvas.is_fly is False
        and "Free-Fly-Mode" in win.mode_toggle.toolTip(),
        "label=%r checked=%s is_fly=%s"
        % (win.mode_toggle.text(), win.mode_toggle.isChecked(),
           win.canvas.is_fly))

    win.mode_toggle.click()
    app.processEvents()
    flying = (win.mode_toggle.text(), win.mode_toggle.isChecked(),
              win.canvas.is_fly)
    win.mode_toggle.click()
    app.processEvents()
    chk("clicking the mode toggle switches camera, label and check together",
        flying == (VIEW_MODES[True][0], True, True)
        and (win.mode_toggle.text(), win.mode_toggle.isChecked(),
             win.canvas.is_fly) == (VIEW_MODES[False][0], False, False),
        "on click -> %r | off click -> %r" % (flying, win.mode_toggle.text()))

    # The label changes between the two words, so a hard-coded width would
    # clip one of them. UI_RULES.md's measured-width rule, checked on the one
    # button whose label is not fixed.
    from PySide6.QtGui import QFontMetrics
    fm = QFontMetrics(win.mode_toggle.font())
    widest = max(fm.horizontalAdvance(t) for t, _ in VIEW_MODES.values())
    chk("the mode toggle is wide enough for both mode names",
        win.mode_toggle.width() >= widest
        and all(fm.horizontalAdvance(t) <= win.mode_toggle.width()
                for t, _ in VIEW_MODES.values()),
        "width=%dpx widest label=%dpx (%s)"
        % (win.mode_toggle.width(), widest,
           max((fm.horizontalAdvance(t), t) for t, _ in VIEW_MODES.values())[1]))

    # --- the sidebar is gone -----------------------------------------------
    chk("no group box is left outside a popover",
        all(_has_popover_ancestor(g) for g in win.findChildren(QGroupBox)),
        "%d group boxes, all in popovers" % len(win.findChildren(QGroupBox)))
    chk("nothing still claims a fixed 360px sidebar",
        not [w for w in win.findChildren(QWidget)
             if w.width() == 360 and w.isVisible()],
        "fixed-width widgets: %s"
        % [w.objectName() or type(w).__name__
           for w in win.findChildren(QWidget) if w.width() == 360])


    # The sidebar's 360px is gone, so the scene should now have the whole
    # window. This is the assertion the whole migration existed to satisfy.
    chk("canvas reclaimed the sidebar's width",
        win.canvas.native.width() > 1400
        and win.canvas.native.width() > 0.95 * win.width(),
        "canvas=%dpx window=%dpx" % (win.canvas.native.width(), win.width()))
