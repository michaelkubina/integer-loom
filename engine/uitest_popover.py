"""UI checks: popovers: geometry, opening, exclusivity, dismissal, live signals.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    bar, cell = ctx.bar, ctx.cell
    from uitest import _click_outside, _press_escape
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QWidget
    from ui_main import POPOVER_MAX_H
    # --- popovers: three groups moved off the sidebar into the bar ---------
    chk("six popovers registered",
        len(win._popovers) == 6, "popovers=%d" % len(win._popovers))
    chk("all popovers start hidden",
        all(not p.isVisible() for p in win._popovers))
    tools = win.bar_tools
    chk("triggers live in the bar, not the sidebar",
        tools.parentWidget() is bar
        and all(p._trigger.parentWidget() is tools for p in win._popovers),
        "tools parent=%s" % (tools.parentWidget().objectName() or "-"))

    # A moved group must exist exactly once: a copy left behind in the sidebar
    # would double-connect every signal and silently apply each toggle twice.
    for title in ("Classes", "Divisibility", "Fibre",
                     "Omega Layers (visible levels)",
                     "omega Sub-layers (visible levels)",
                     "Datasets / Series"):
        found = [g for g in win.findChildren(QGroupBox) if g.title() == title]
        chk("exactly one %r group exists" % title,
            len(found) == 1, "copies=%d" % len(found))
        if found:
            # Tall hosts sit inside a scroll area, so walk up to the popover
            # rather than assuming the group is its direct child.
            node = found[0].parentWidget()
            while node is not None and node.objectName() != "popover":
                node = node.parentWidget()
            chk("%r is hosted in a popover" % title, node is not None,
                "no popover ancestor")

    # Height only exists once the popover has been laid out, so measure it shown.
    tall = []
    for p in win._popovers:
        win._show_popover(p)
        app.processEvents()
        tall.append(p.height())
    win._close_popover()
    app.processEvents()
    chk("no popover outgrows the window or its height cap",
        all(h <= POPOVER_MAX_H + 40 for h in tall)
        and all(h <= cell.height() for h in tall),
        "shown heights=%s cap=%d cell_h=%d" % (tall, POPOVER_MAX_H, cell.height()))
    # The cap has to actually engage, not merely not be exceeded: the tall host
    # must have been wrapped in a scroll area, or the bound is just slack.
    lay_host = next(g for g in win.findChildren(QGroupBox)
                    if g.title() == "Classes")
    node = lay_host.parentWidget()
    while node is not None and not isinstance(node, QScrollArea):
        node = node.parentWidget()
    chk("a tall host is wrapped in a scroll area", node is not None,
        "wrapped=%s" % (node is not None))

    # Clamping is only observable for a panel wide enough to overrun the cell:
    # squeezing the window cannot do it, because the fixed sidebar floors the
    # cell at 510px. Datasets/Series is the next migration and is much wider
    # than the bar's right-hand triggers, so probe with a deliberately wide host.
    from ui_main import Popover
    wide_host = QGroupBox("wide")
    wide_probe = QLabel("x" * 400)
    wide_probe.setFixedWidth(2400)
    wide_layout = QHBoxLayout(wide_host)
    wide_layout.addWidget(wide_probe)
    wide = Popover(wide_host, cell)
    wide._trigger = QPushButton("probe")
    cell_layout = cell.layout()
    spare = QWidget()
    cell_layout.addWidget(spare, 0, 0, alignment=Qt.AlignRight)
    wide._trigger = spare
    wide.reposition()
    app.processEvents()
    wide.show()
    wide.reposition()
    app.processEvents()
    chk("a panel wider than its trigger is clamped inside the cell",
        wide.geometry().left() >= 0
        and wide.geometry().right() <= cell.width(),
        "wide geom=%s cell_w=%d" % (wide.geometry(), cell.width()))
    chk("a wide panel is never laid out wider than the cell",
        wide.width() <= cell.width(),
        "wide.width=%d cell_w=%d" % (wide.width(), cell.width()))
    wide.hide()
    wide.setParent(None)
    wide.deleteLater()
    wide_host.deleteLater()
    cell_layout.removeWidget(spare)
    spare.deleteLater()
    app.processEvents()

    # Same story vertically: the scroll cap keeps popovers short enough that the
    # bottom clamp only engages in a short window, so make one.
    win.resize(1560, 320)
    app.processEvents()
    tall_pop = win._popovers[0]
    win._show_popover(tall_pop)
    app.processEvents()
    chk("a popover is pulled up inside a short window",
        tall_pop.geometry().bottom() <= cell.height()
        and tall_pop.geometry().height() <= cell.height(),
        "geom=%s cell_h=%d" % (tall_pop.geometry(), cell.height()))
    win._close_popover()
    win.resize(1560, 900)
    app.processEvents()

    # --- opening, exclusivity, dismissal -----------------------------------
    lay_pop, div_pop, fib_pop = win._popovers[0], win._popovers[1], win._popovers[2]
    lay_pop._trigger.click()
    app.processEvents()
    chk("trigger opens its popover",
        lay_pop.isVisible() and lay_pop._trigger.isChecked()
        and win._open_popover is lay_pop)
    gl = lay_pop.mapToGlobal(QPoint(0, 0))
    trig_gl = lay_pop._trigger.mapToGlobal(QPoint(0, lay_pop._trigger.height()))
    chk("popover drops directly below its trigger",
        abs(gl.y() - trig_gl.y()) <= 2 and abs(gl.x() - trig_gl.x()) <= 2,
        "pop=(%d,%d) below-trigger=(%d,%d)"
        % (gl.x(), gl.y(), trig_gl.x(), trig_gl.y()))
    chk("popover stays inside the canvas cell",
        lay_pop.geometry().right() <= cell.width()
        and lay_pop.geometry().bottom() <= cell.height(),
        "geom=%s cell=%dx%d" % (lay_pop.geometry(), cell.width(), cell.height()))

    div_pop._trigger.click()
    app.processEvents()
    chk("opening a second popover closes the first",
        div_pop.isVisible() and not lay_pop.isVisible()
        and not lay_pop._trigger.isChecked()
        and win._open_popover is div_pop)

    div_pop._trigger.click()
    app.processEvents()
    chk("clicking the same trigger again closes it",
        not div_pop.isVisible() and win._open_popover is None)

    fib_pop._trigger.click()
    app.processEvents()
    chk("Escape dismisses the open popover",
        _press_escape(win) and not fib_pop.isVisible()
        and win._open_popover is None and not fib_pop._trigger.isChecked())

    lay_pop._trigger.click()
    app.processEvents()
    chk("a click outside dismisses the open popover",
        lay_pop.isVisible()
        and _click_outside(win) and not lay_pop.isVisible()
        and win._open_popover is None)

    # --- signals must survive the reparent ---------------------------------
    lay_pop._trigger.click()
    app.processEvents()
    lname = next(iter(win.layer_checks))
    cb = win.layer_checks[lname]
    was = win.engine.visible[lname]
    cb.setChecked(not was)
    app.processEvents()
    chk("a checkbox inside a popover still drives the engine",
        win.engine.visible[lname] == (not was),
        "%s: %s -> %s (engine=%s)"
        % (lname, was, cb.isChecked(), win.engine.visible[lname]))
    cb.setChecked(was)
    app.processEvents()
    win._close_popover()
