"""Popover management for the Integer Loom window.

Owns the open/close/dismiss state machine for the rule-bar popovers and the
overlay hosts (help button, inspector, fly hint, focus count). One popover
open at a time; a click outside dismisses it.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtWidgets import (
    QFrame,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import UI_BUTTON_H, UI_GAP


POPOVER_MAX_H = 420
POPOVER_GAP = UI_GAP


class Popover(QFrame):
    """A panel that opens beside a bar trigger and dismisses on click-away.

    Parented to the canvas cell rather than to its trigger button, because a
    popover is routinely wider than the button that opens it and has to be
    allowed to overlap the scene. Sizing follows the hosted widget, clamped to
    the cell so a wide panel never hangs off the right edge.

    `above` places the panel over its trigger instead of under it. The rule bar
    sits on the bottom edge, so a panel dropping below it would fall off the
    window; the data pickers and the menus therefore open upward.
    """

    def __init__(self, host, parent, above=False):
        super().__init__(parent)
        self.setObjectName("popover")
        self._above = bool(above)
        self._trigger = None
        outer = QVBoxLayout(self)
        # No contents margins: QFrame#popover carries `padding` in the .qss,
        # and the two stack, so setting both would double the inset.
        if host.sizeHint().height() > POPOVER_MAX_H:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(host)
            outer.addWidget(scroll)
        else:
            outer.addWidget(host)
        self.setVisible(False)

    def reposition(self):
        """Anchor on the trigger, above it or below, clamped in the parent cell."""
        if self._trigger is None:
            return
        parent = self.parentWidget()
        want_w = self.sizeHint().width()
        want_h = self.sizeHint().height()
        if self._above:
            anchor = self._trigger.mapTo(parent, QPoint(0, -POPOVER_GAP))
            y = anchor.y() - want_h
        else:
            anchor = self._trigger.mapTo(
                parent, QPoint(0, self._trigger.height()))
            y = anchor.y()
        x = min(max(0, anchor.x()), max(0, parent.width() - want_w))
        y = min(max(0, y), max(0, parent.height() - want_h))
        self.setGeometry(x, y, min(want_w, parent.width()),
                         min(want_h, parent.height()))

    def contains_global(self, point):
        """Is this global point inside the visible popover?

        `rect()` and not `geometry()`: mapFromGlobal answers in this widget's
        own coordinates, where the top left is (0, 0), while geometry() is
        expressed in the parent's. Comparing the two silently mixes coordinate
        spaces, and since the popover sits hundreds of pixels right of the
        parent origin, every point inside it tested as outside -- so the first
        click on any hosted control dismissed the panel. `rect()` is exactly
        the widget's extent in the space mapFromGlobal returns.
        """
        return self.isVisible() and self.rect().contains(
            self.mapFromGlobal(point))


class PopoverManager:
    """Own the popover open/close/dismiss state and the overlay hosts.

    One instance per window. Tracks the open popover, builds the rule-bar
    triggers, and provides the click-away filter and the lifted overlay hosts
    (help, inspector, fly hint, focus count).
    """

    def __init__(self, window):
        self.window = window
        self._popovers = []
        self._open_popover = None
        self._rule_export_index = 0

    def make_popover(self, host, parent, above=False):
        """Build one popover bound to `host`; `above` opens it upward."""
        pop = Popover(host, parent, above=above)
        self._popovers.append(pop)
        return pop

    def add_rule_popover(self, label, host, tooltip=""):
        """Give `host` a trigger in the rule bar, floating above the bar.

        `host` is an ordinary group box built by the sidebar code; this only
        decides where it lives, so migrating a group means moving it here, not
        rewriting it. The trigger goes immediately before the export button
        (`_rule_export_index`), which keeps the menus and pickers in the middle
        of the bar and the export at its right end whatever is added.
        """
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setToolTip(tooltip or label)
        btn.setFixedHeight(UI_BUTTON_H)
        self.window.rule_bar.layout().insertWidget(self._rule_export_index, btn)
        self._rule_export_index += 1
        pop = self.make_popover(
            host, self.window.canvas.native.parentWidget(), above=True)
        pop._trigger = btn
        btn.clicked.connect(lambda _=False, p=pop: self.toggle(pop))
        return pop

    def toggle(self, pop):
        """Show `pop`, or hide it when it is the one already open."""
        if self._open_popover is pop:
            self.close()
        else:
            self.show(pop)

    def show(self, pop):
        """Show `pop` above or below its trigger, inside the window."""
        if self._open_popover is not None and self._open_popover is not pop:
            self.close()
        if pop is getattr(self.window, "_macros_pop", None):
            self.window.macro_manager.populate_macros()
        pop._trigger.setChecked(True)
        pop.reposition()
        pop.show()
        pop.raise_()
        self._open_popover = pop

    def close(self):
        """Close the open popover, if any."""
        if self._open_popover is None:
            return
        self._open_popover.hide()
        if self._open_popover._trigger is not None:
            self._open_popover._trigger.setChecked(False)
        self._open_popover = None

    def dismiss_on_click(self, obj, ev):
        """Dismiss an open popover on a click anywhere else. Qt eventFilter body."""
        if (self._open_popover is not None
                and ev.type() in (QEvent.MouseButtonPress,
                                  QEvent.MouseButtonRelease)):
            at = ev.globalPosition().toPoint()
            inside = self._open_popover.contains_global(at)
            if not inside and self._open_popover._trigger is not None:
                inside = self._open_popover._trigger.rect().contains(
                    self._open_popover._trigger.mapFromGlobal(at))
            if not inside:
                self.close()
        return False

    def drop_below_top_bar(self, widget, right=UI_GAP):
        """Host `widget` at the cell's top-right, just under the action bar.

        `sizeHint()`, not `height()`: the bar has not been laid out when this
        runs, and a widget's height before that is the default 480, which put
        the button in the middle of the canvas instead of under the bar.
        """
        clearance = self.window.bar.sizeHint().height() + UI_GAP
        host = QWidget()
        host.setObjectName("overlayHost")
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, clearance, right, 0)
        lay.addWidget(widget, alignment=Qt.AlignRight)
        lay.setSizeConstraint(QVBoxLayout.SetFixedSize)
        return host

    def lift_above_bar(self, widget, clearance, right=0):
        """Float `widget` clear of the rule bar.

        A bottom-anchored overlay would sit underneath the bar. A transparent
        host whose layout carries a bottom margin lifts the child clear by the
        bar's height; the child keeps its own attributes and only gains a
        parent. `right` adds a right margin for the corner boxes.

        The host is only transparent because `QWidget#overlayHost` says so in
        the .qss. It has to be named for that rule to reach it, and it does
        need it: every overlay shares the cell with the canvas and with the
        others, so an unnamed host takes the `QWidget` background and paints
        an opaque panel over whatever it overlaps. The inspector's host is
        taller than the inspector -- the clearance is a bottom margin, so the
        host runs down past the frame to hold it clear -- which put that panel
        squarely on top of the count box in the lower-right corner.
        """
        host = QWidget()
        host.setObjectName("overlayHost")
        host.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 0, right, clearance)
        lay.addWidget(widget)
        lay.setSizeConstraint(QVBoxLayout.SetFixedSize)
        return host