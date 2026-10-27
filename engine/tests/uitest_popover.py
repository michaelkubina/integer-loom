"""UI checks: the five rule-bar popovers: placement, geometry, dismissal.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.

What moved with the sidebar: the carrier picker, the datasets section and the
series box left the column for the rule bar, split into one picker each, and
joined by the macros menu and the screenshot tool. The bar is on the bottom
edge of the window, so these panels open UPWARD, and the geometry that follows
from that is the half of this file that is new.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    cell = ctx.cell
    from uitest import _click_outside, _press_escape
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtWidgets import (QGroupBox, QHBoxLayout, QLabel,
                                   QPushButton, QScrollArea, QWidget)
    from app.ui.popover_manager import POPOVER_GAP, POPOVER_MAX_H, Popover

    # --- what is in the bar, and in what order ---------------------------
    want = ["Macros", "Carrier", "Datasets", "Series", "Screenshot"]
    got = [p._trigger.text() for p in win._popovers]
    chk("five popovers are registered, in reading order",
        got == want, "triggers=%s" % got)
    chk("all popovers start hidden",
        all(not p.isVisible() for p in win._popovers))
    chk("every trigger lives in the rule bar, not the sidebar",
        all(p._trigger.parentWidget() is win.rule_bar
            for p in win._popovers),
        "parents=%s" % [p._trigger.parentWidget().objectName()
                        for p in win._popovers])
    row = win.rule_bar.layout()
    idx = [row.indexOf(p._trigger) for p in win._popovers]
    chk("the five triggers sit between the store button and the export",
        row.indexOf(win.macro_store_btn) < min(idx)
        and max(idx) < row.indexOf(win.rule_export_btn),
        "store=%d triggers=%s export=%d"
        % (row.indexOf(win.macro_store_btn), idx,
           row.indexOf(win.rule_export_btn)))

    # A group must exist exactly once: a copy left behind in the sidebar would
    # double-connect every signal and silently apply each toggle twice.
    for title in want:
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
        "shown heights=%s cap=%d cell_h=%d"
        % (tall, POPOVER_MAX_H, cell.height()))
    # The cap has to actually engage, not merely not be exceeded: a host whose
    # own content is taller than the cap must have been wrapped in a scroll
    # area. Which host that is depends on the shipped lists, so read them
    # rather than naming one -- the Series box was named here and stopped
    # qualifying when its store shrank, which failed a working popover.
    tall_hosts = [g for g in win.findChildren(QGroupBox)
                  if g.sizeHint().height() > POPOVER_MAX_H]
    wrapped = []
    for g in tall_hosts:
        node = g.parentWidget()
        while node is not None and node.objectName() != "popover":
            node = node.parentWidget()
        wrapped.append(node is not None
                       and node.findChild(QScrollArea) is not None)
    chk("a tall host is wrapped in a scroll area",
        bool(tall_hosts) and all(wrapped),
        "tall=%s wrapped=%s" % ([g.title() for g in tall_hosts], wrapped))

    # The four removed groups must be GONE, not merely un-tickable: a leftover
    # Classes box would carry 15 checkboxes wired to a filter nothing can set,
    # and a leftover Divisibility box would restore a congruence from the
    # session that no control on screen shows or can clear.
    gone = [g.title() for g in win.findChildren(QGroupBox)
            if g.title() in ("Classes", "Divisibility",
                             "Omega Layers (visible levels)",
                             "omega Sub-layers (visible levels)")]
    chk("the four removed filter groups are gone", not gone,
        "still present=%s" % (gone or "none"))

    # Clamping is only observable for a panel wide enough to overrun the cell,
    # and the sidebar that used to floor the cell at 510px is gone, so the
    # probe is a deliberately wide host rather than a squeezed window.
    wide_host = QGroupBox("wide")
    wide_probe = QLabel("x" * 400)
    wide_probe.setFixedWidth(2400)
    wide_layout = QHBoxLayout(wide_host)
    wide_layout.addWidget(wide_probe)
    wide = Popover(wide_host, cell)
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

    # Same story vertically, and here it has to be the real Series panel: an
    # upward panel is pulled up by its own height, so a short window is what
    # tests the clamp that keeps it inside the cell.
    win.resize(1560, 320)
    app.processEvents()
    tall_pop = next(p for p in win._popovers
                    if p._trigger.text() == "Series")
    win._show_popover(tall_pop)
    app.processEvents()
    chk("an upward panel is pulled up inside a short window",
        tall_pop.geometry().top() >= 0
        and tall_pop.geometry().bottom() <= cell.height()
        and tall_pop.geometry().height() <= cell.height(),
        "geom=%s cell_h=%d" % (tall_pop.geometry(), cell.height()))
    win._close_popover()
    win.resize(1560, 900)
    app.processEvents()

    # --- the anchor: above the trigger, one gap clear of the bar ----------
    # The bar sits on the bottom edge, so a panel below it would leave the
    # window. The bottom edge of the panel has to be POPOVER_GAP above the TOP
    # of its trigger -- below it would put the panel on the wrong side of the
    # strip entirely, which no amount of "it is on screen" would catch.
    off_anchor, off_cell = [], []
    for p in win._popovers:
        win._show_popover(p)
        app.processEvents()
        pop_bottom = p.mapToGlobal(QPoint(0, p.height())).y()
        pop_left = p.mapToGlobal(QPoint(0, 0)).x()
        trig_top = p._trigger.mapToGlobal(QPoint(0, 0)).y()
        trig_left = p._trigger.mapToGlobal(QPoint(0, 0)).x()
        if abs(pop_bottom - (trig_top - POPOVER_GAP)) > 2:
            off_anchor.append((p._trigger.text(), pop_bottom, trig_top))
        if (pop_left > trig_left + 2
                or p.geometry().right() > cell.width()
                or p.geometry().bottom() > cell.height()):
            off_cell.append((p._trigger.text(), p.geometry(), cell.width(),
                             cell.height()))
        win._close_popover()
        app.processEvents()
    chk("every panel opens above its trigger, one gap clear of the bar",
        not off_anchor,
        "gap=%d off-by=%s" % (POPOVER_GAP, off_anchor[:3]))
    chk("every panel stays inside the canvas cell",
        not off_cell, "offenders=%s" % (off_cell[:3] or "none"))

    # --- opening, exclusivity, dismissal -----------------------------------
    first_pop = win._popovers[0]
    first_pop._trigger.click()
    app.processEvents()
    chk("trigger opens its popover",
        first_pop.isVisible() and first_pop._trigger.isChecked()
        and win._open_popover is first_pop)

    first_pop._trigger.click()
    app.processEvents()
    chk("clicking the same trigger again closes it",
        not first_pop.isVisible() and win._open_popover is None)

    first_pop._trigger.click()
    app.processEvents()
    chk("Escape dismisses the open popover",
        _press_escape(win) and not first_pop.isVisible()
        and win._open_popover is None and not first_pop._trigger.isChecked())

    first_pop._trigger.click()
    app.processEvents()
    chk("a click outside dismisses the open popover",
        first_pop.isVisible()
        and _click_outside(win) and not first_pop.isVisible()
        and win._open_popover is None)

    # Opening one must close the other: two panels over the same strip is how
    # a reader edits the wrong thing while looking at the right one.
    first_pop._trigger.click()
    app.processEvents()
    win._popovers[1]._trigger.click()
    app.processEvents()
    chk("opening a second panel closes the first",
        win._popovers[1].isVisible() and not first_pop.isVisible()
        and win._open_popover is win._popovers[1],
        "open=%s" % (win._open_popover._trigger.text()
                     if win._open_popover else None))
    win._close_popover()
    app.processEvents()
