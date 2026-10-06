"""PySide6 shell for the K(n) Explorer.

One pane: the VisPy VolumeCanvas with every control floating on top of it.
A full-width action bar across the top carries the view mode, the K-axis, the
display mode, the Regular/Free-Fly mode toggle, the point size and the camera
snaps; two trigger buttons open popovers for the groups that are too big for a
strip (K-Fiber, Datasets). Every filter is the rule field: the Classes, Divisibility
and Omega/omega level pickers were checkboxes that set one query between them, and
the rule field says the same query directly. The rule field sits bottom-centre
like a search bar and the point inspector bottom-right. Hover picking drives the inspector in real time, and the
inspector reads the same way in both view modes: one payload, no per-mode
branch. The four overlays share one grid cell, so they stack by the order they
were added, and the inspector is raised explicitly to stay above the rule bar.

There is no n size scale. Both view modes are logarithmic in x -- the
Moment-Fibre mode's x is M1, which is ln n by definition, and the separation
mode's x is ln n written out -- so a scale control could only ever have put a
linear n back on an axis, undoing the mode it was meant to serve.

The controls are the same widget objects the old 360px sidebar used, moved
rather than reimplemented, so their signal wiring has a single owner.

The mouse is one declared schema, `MOUSE_SCHEMA` below: left-drag rotates the
coordinate system, the wheel zooms in notches, wheel-drag zooms
fractionlessly, right-drag pans. The window dispatches it and the orbit camera
answers no mouse of its own; see UI_RULES.md section 7.

There are two cameras and one way in and out of each: Regular (the turntable,
WASD pans) and Free-Fly (first person, hold the left button to look). F11 and
the bar's toggle are the same action, ESC leaves free-fly first, and the
canvas is built with keys=None because vispy's "interactive" preset would take
F11 for fullscreen and ESC for closing the app. See section 8.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, QPoint, QTimer, Qt
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from vispy.util import keys

from vispy_canvas import (
    PICK_RADIUS_PX,
    POINT_SIZE_DEFAULT_INDEX,
    POINT_SIZE_STEPS,
    VolumeCanvas,
)

# One button per coordinate plane, plus the oblique default. This used to be
# six compass faces (Top/Bottom/Left/Right/Fwd/Back), which is two views of
# each plane, and compass names mean nothing without a reference frame.
#
# The mapping is not a guess. The turntable camera looks along +y at
# azimuth=elevation=0, elevation turns about the scene x-axis and azimuth
# about the scene z-axis, so:
#
#   elevation = +-90  -> looking down the z axis (Omega) -> screen shows X, Y
#   azimuth    = 90   -> looking along -x                 -> screen shows Y, Z
#   azimuth    = 0    -> looking along +y                 -> screen shows X, Z
#
# So these three cover every plane, and the axis pair in each name is the pair
# the button actually puts on screen. The opposite side of each plane was
# dropped, not merged: the mirror image shows the same structure.
VIEW_CUBE = {
    "Top X/Y": (0.0, 90.0),
    "Side Y/Z": (90.0, 0.0),
    "Front X/Z": (0.0, 0.0),
    # The default oblique 3/4 view, and the only way back to it: it restores
    # the angle, which is the only thing the three above do not. All four
    # re-fit the zoom (_on_cube_view calls reset_view for every one), so any of
    # them is a way out of a bad zoom -- which is why the nav Reset beside them
    # could be removed without losing anything. What separates this one is that
    # it is not an axis pair, and it is the way home.
    "Default": (-55.0, 28.0),
}

# What each plane button is for, for the tooltip. The world axes are X, Y, Z
# because that is what the camera is defined in; the canvas labels the same
# axes with the live column names, so the tooltip says which quantity is which.
VIEW_CUBE_HELP = {
    "Top X/Y": "look down the z axis (Omega, the layer index): "
               "the horizontal axis is X, the vertical axis is Y",
    "Side Y/Z": "look along the x axis: the horizontal axis is Y, "
                "the vertical axis is Z",
    "Front X/Z": "look along the y axis: the horizontal axis is X, "
                 "the vertical axis is Z",
    "Default": "the default oblique 3/4 view, and the way back to it from any "
               "of the other three; re-fits the zoom, as all four do",
}

# ---- the two camera modes the bar toggles between --------------------------
# The keys first, because the modes' help text is written in terms of them.
# Both are owned by VolumeWindow._on_key rather than by vispy, which binds F11
# to fullscreen and Escape to "close the canvas" under keys="interactive" and
# does not consult `handled` -- so a later handler cannot claim them back.
MODE_TOGGLE_KEY = "F11"
MODE_EXIT_KEY = "Escape"
# F1 is the conventional help key and is in the engine's own KEYMAP, so it
# reaches the handler below without being special-cased into the key table.
RULE_HELP_KEY = "F1"
RULE_HELP_KEY_HELP = "F1"
# Steps to the next point under a stationary cursor. Tab, because it is the key
# that means "the thing I am looking at", and because every other key in the
# table is a single letter or a function key, so it cannot collide with a pan or
# a preset. Shift-Tab walks back.
PICK_CYCLE_KEY = "Tab"
PICK_CYCLE_KEY_HELP = "Tab"
# How each key is *spelled* in the on-screen help. "Escape" is written "ESC" on
# the hint strip, and a string typed into a tooltip is a string no test can
# check; declared here, the help text and the check cannot drift apart.
MODE_TOGGLE_KEY_HELP = "F11"
MODE_EXIT_KEY_HELP = "ESC"

# What the free-fly overlay says. Declared here because the overlay's text and
# the key that dismisses it are one statement: if the escalation order changes,
# this has to change with it.
FLY_HINT_TEXT = "%s to exit free-fly mode" % MODE_EXIT_KEY_HELP

# The mode toggle's label is the mode that is *live* rather than the action it
# performs: over the button's life it has to read "Regular" and then "Free-Fly",
# so the fixed width below is measured across both words. Putting the full mode
# names in the tooltips is what makes the button's shorter labels unambiguous --
# the bar is a 30px strip. Each tooltip names the keys that work *in that mode*,
# which is why they are two strings and not one: Escape does not leave Regular
# mode, it falls through to a popover or the window, and promising otherwise
# would be a lie in a help text.
VIEW_MODES = {
    False: ("Regular",
            "Regular mode: the mouse orbits the volume, WASD pans. "
            "Click or press %s for Free-Fly-Mode." % MODE_TOGGLE_KEY_HELP),
    True: ("Free-Fly",
           "Free-Fly-Mode: hold the left mouse button to look around, "
           "WASD flies. Click or press %s to return to Regular mode, or %s "
           "to switch back to it." % (MODE_EXIT_KEY_HELP,
                                     MODE_TOGGLE_KEY_HELP)),
}

# ---- the mouse-button schema -----------------------------------------------
# Declared once, and the only authority: the dispatch below reads this table,
# the nav tooltip is generated from it, and main.py's --uitest holds the
# behaviour to it. See UI_RULES.md section 7.
#
# `button` is vispy's mouse id, which is not Qt's: 1 left, 2 right, 3 the wheel
# button. A wheel *scroll* carries no button at all, so its row is 0, which is
# also why the table has a wheel row next to the wheel-button row and not
# instead of it: the two are separate gestures, one stepped and one not.
MOUSE_SCHEMA = (
    {"gesture": "left-drag", "button": 1, "action": "rotate",
     "help": "rotate the coordinate system / volume"},
    {"gesture": "wheel", "button": 0, "action": "zoom-notch",
     "help": "zoom in / out, one notch per click"},
    {"gesture": "wheel-drag", "button": 3, "action": "zoom-drag",
     "help": "fractionless zoom in / out"},
    {"gesture": "right-drag", "button": 2, "action": "pan",
     "help": "pan"},
)

# Button id -> action, for the drag dispatch. Button 0 (the wheel scroll) is
# absent on purpose: it is not a drag, it has no press to anchor to.
MOUSE_SCHEMA_BY_BUTTON = {row["button"]: row["action"]
                          for row in MOUSE_SCHEMA if row["button"]}

# Pan also answers to Shift+left-drag. It is not a row, because it adds no
# button: it re-points the left button the schema already gives to rotation,
# which is why it is declared here rather than as a fifth row. It was joined
# by a "Pan mode" toggle until the schema landed, and the toggle went when the
# alias was all that was left of it -- a bar control that re-points a gesture
# the same schema already routes is a second place to change the same decision.
MOUSE_PAN_ALIASES = ("shift+left-drag",)

# The alias is named in the bar's help, so the sentence has to agree with how
# many there are: one alias "also pans", several "also pan".
MOUSE_ALIAS_PHRASE = (
    "%s also pans" % MOUSE_PAN_ALIASES[0] if len(MOUSE_PAN_ALIASES) == 1 else
    "%s and %s also pan" % (", ".join(MOUSE_PAN_ALIASES[:-1]), MOUSE_PAN_ALIASES[-1])
)

MOUSE_SCHEMA_SUMMARY = "  ·  ".join(
    "%s: %s" % (row["gesture"], row["help"]) for row in MOUSE_SCHEMA
) + "  ·  " + MOUSE_ALIAS_PHRASE

# Degrees of orbit per pixel of horizontal drag, the rate vispy's turntable
# uses, kept so the rotation feels as it did before the schema was declared.
ROTATE_DEG_PER_PX = 0.5
# One wheel notch, also vispy's. Kept separate from the drag rate on purpose:
# a notch is a fixed step, a drag is a rate, and averaging them into one number
# would make one of the two gestures wrong.
ZOOM_NOTCH = 1.1
# The fractionless rate: the zoom factor is exp(rate * pixels dragged), so the
# response is continuous in the pointer and proportional at every scale, rather
# than a per-pixel multiplier. Dragging up zooms in, at any starting scale.
ZOOM_DRAG_PER_PX = 0.007
# Both zoom paths stop here. A drag is continuous, so without a bound a single
# fast sweep could put the camera thousands of orders of magnitude inside or
# outside the volume, and a clamped zoom is still continuous inside the range:
# the clamp is reached by holding still at the end of the gesture, never by
# overshooting and snapping back.
ZOOM_SCALE_MIN = 1e-3
ZOOM_SCALE_MAX = 1e3

# ---- UI tokens -------------------------------------------------------------
# One place for every colour and size in the engine chrome. These are not
# taste alone: the ratios below are verified in main.py's --uitest, which
# fails the build if a token stops being legible on a dark panel.

# The single font family for the whole engine. Monospaced, because almost
# everything printed here is a number, a prime, an exponent or a log, and those
# only read as a row if they line up. The generic family is used on purpose: it
# resolves to a fixed-pitch face that is guaranteed to exist, and it keeps the
# inspector on the same face as everything else. See UI_RULES.md.
UI_FONT_FAMILY = "monospace"
# One size for the whole engine, including the bar. Size used to vary by role
# (7pt in the bar, 8pt in the rule field and inspector) and read as an
# inconsistency rather than a hierarchy, since the bar holds no long text.
UI_FONT_PT = 8

# Panels: one background for every frame, popover, bar and overlay. They were
# three near-identical darks, which is the worst case: too similar to read as
# a family, different enough to look like an accident. The alpha is high enough
# that a bright point passing behind a panel cannot wash out its text (worst
# case measured at 5.9:1 over pure white), while still letting the scene glow
# faintly through.
UI_PANEL_BG = "rgba(21,27,37,242)"
# Fields sit a step lighter than the panel so an input reads as a surface you
# can put the caret in, rather than as a hole in the panel.
UI_FIELD_BG = "#202a3b"
# Panel rules and dividers: present, quiet.
UI_BORDER = "#333e52"
# Interactive controls get a clearly lighter border (3.15:1 on the field, above
# the 3:1 that WCAG asks of a UI boundary) and a much lighter one on focus, so
# "is this the thing I am typing in" is answerable without reading the label.
UI_BORDER_INPUT = "#5f7799"
UI_BORDER_FOCUS = "#8fb4e8"
# Text is always light: this is a dark UI and the platform default is black on
# near-white, which is unreadable here. Contrast on UI_PANEL_BG:
UI_TEXT = "#cfe3ff"          # 13.2:1  ordinary text
UI_TEXT_STRONG = "#e8eef7"   # 14.8:1  headline, the inspector's own colour
UI_TEXT_DIM = "#8fa3bf"      #  6.7:1  secondary text, still fully legible
UI_ACCENT = "#7fb0ff"        #  7.9:1  focus ring, checked tick
UI_OK = "#8fd48a"
UI_ERR = "#e08b7d"
# Disabled is exempt from the text contrast rules, but not from being visible.
UI_TEXT_DISABLED = "#7d8798"
UI_FONT = "font-family:%s; font-size:%dpt;" % (UI_FONT_FAMILY, UI_FONT_PT)

# The fibre-set mode, said three ways: the tag in a list row, the explanation on
# that tag, and what the count beside it is counting. They live here rather than
# inline because the same four modes have to read the same way in the row, the
# tooltip and the add-row hint, and one of them drifting is how a list becomes
# unreadable.
FIBRE_KIND = {"anywhere": "any", "starts": "start", "ends": "end",
              "ray": "ray"}
FIBRE_KIND_TIPS = {
    "anywhere": "Anywhere: the core appears anywhere in the factorisation, "
                "with every exponent typed exact and a free tail either side.",
    "starts": "Starts with: the core is the prefix, so no prime may sit below "
              "its first one.",
    "ends": "Ends with: the core is the suffix, so no prime may sit above its "
            "last one.",
    "ray": "Power ray: the powers of the base.",
}
FIBRE_COUNT_TIPS = {
    "anywhere": "every n containing this core, exponents exact, any tail",
    "starts": "every n whose factorisation starts with this core",
    "ends": "every n whose factorisation ends with this core",
}

# A control is anything you can click, type into or scroll. Kept as a helper
# because the border is the whole point: the fill of a checkbox or a spin box
# is small, so the boundary is what makes it look interactive.
def _control(extra=""):
    return ("{ background:%s; border:1px solid %s; border-radius:3px; %s%s}"
            % (UI_FIELD_BG, UI_BORDER_INPUT, UI_FONT, extra))


# Applies to the window, so it cascades to every child including the widgets
# that used to ship no stylesheet at all. Those mattered: QSpinBox, QCheckBox,
# QPlainTextEdit and the scroll area were resolving to the platform's light
# theme (black on #efefef), i.e. bright white blocks punched into a dark UI.
UI_QSS = (
    "QWidget{ %s color:%s; }" % (UI_FONT, UI_TEXT)
    + " QLabel{ color:%s; %s}" % (UI_TEXT, UI_FONT)
    + " QGroupBox{ color:%s; %s border:1px solid %s; border-radius:5px;"
      " margin-top:7px; padding-top:5px; }"
      % (UI_TEXT, UI_FONT, UI_BORDER)
    + " QGroupBox::title{ subcontrol-origin:margin; left:6px; color:%s; %s}"
      % (UI_TEXT_DIM, UI_FONT)
    # Text entry. Border is what distinguishes a field from a label.
    + " QLineEdit%s QPlainTextEdit%s" % (_control(), _control())
    + " QLineEdit:focus, QPlainTextEdit:focus{ border:2px solid %s; }"
      % UI_BORDER_FOCUS
    + " QLineEdit:disabled, QPlainTextEdit:disabled{ background:#191f2b;"
      " border-color:#2b3340; color:%s; }" % UI_TEXT_DISABLED
    # Spin boxes and any combo: the field plus their steppers, which are the
    # part that otherwise stays light.
    + " QSpinBox%s QComboBox%s" % (_control(), _control())
    + " QSpinBox:focus, QComboBox:focus{ border:2px solid %s; }"
      % UI_BORDER_FOCUS
    + " QSpinBox::up-button, QSpinBox::down-button{ background:%s;"
      " border-left:1px solid %s; border-radius:0; }" % (UI_FIELD_BG, UI_BORDER_INPUT)
    + " QSpinBox::up-arrow, QComboBox::down-arrow{ width:5px; height:5px; }"
    # A combo's popup is not a child of the combo. It is its own top-level
    # window, so the QComboBox rule above never reaches it and the list
    # resolves to the platform theme: a white block opening off a dark field.
    # Same class of bug as the scrollbars further down, and it needs its own
    # selector because nothing else can reach it. Filled like a tooltip, which
    # is the other transient surface that floats over the canvas.
    + " QComboBox QAbstractItemView{ background:%s; color:%s;"
      " border:1px solid %s; outline:0; %s}"
      % (UI_FIELD_BG, UI_TEXT, UI_BORDER_INPUT, UI_FONT)
    + " QComboBox QAbstractItemView::item{ padding:3px 6px; }"
    + " QComboBox QAbstractItemView::item:selected, "
      "QComboBox QAbstractItemView::item:hover{ background:#2b3a55; color:%s; }"
      % UI_TEXT
    + " QComboBox QAbstractItemView::item:disabled{ color:%s; }"
      % UI_TEXT_DISABLED
    # Checkbox and radio: the indicator is the control, so it gets the lighter
    # border and a filled dark well, with the tick in the accent colour.
    + " QCheckBox, QRadioButton{ color:%s; %s spacing:5px; background:transparent; }"
      % (UI_TEXT, UI_FONT)
    + " QCheckBox::indicator, QRadioButton::indicator{ width:12px; height:12px;"
      " background:%s; border:1px solid %s; }" % (UI_FIELD_BG, UI_BORDER_INPUT)
    + " QCheckBox::indicator{ border-radius:2px; }"
    + " QRadioButton::indicator{ border-radius:7px; }"
    + " QCheckBox::indicator:hover, QRadioButton::indicator:hover{"
      " border-color:%s; }" % UI_BORDER_FOCUS
    + " QCheckBox::indicator:checked{ background:%s; border-color:%s; }"
      % (UI_ACCENT, UI_ACCENT)
    + " QRadioButton::indicator:checked{ background:%s; border-color:%s; }"
      % (UI_ACCENT, UI_BORDER_FOCUS)
    + " QCheckBox:disabled, QRadioButton:disabled{ color:%s; }" % UI_TEXT_DISABLED
    # Scrolling: a default light scrollbar is the other thing that punched a
    # bright block into a popover.
    + " QScrollArea{ background:transparent; border:none; }"
    + " QScrollBar:vertical{ background:transparent; width:9px; margin:0; }"
    + " QScrollBar::handle:vertical{ background:%s; border-radius:4px;"
      " min-height:22px; }" % UI_BORDER_INPUT
    + " QScrollBar::handle:vertical:hover{ background:%s; }" % UI_BORDER_FOCUS
    + " QScrollBar::add-line, QScrollBar::sub-line{ height:0; width:0; }"
    + " QScrollBar::add-page, QScrollBar::sub-page{ background:transparent; }"
    + " QScrollBar:horizontal{ background:transparent; height:9px; margin:0; }"
    + " QScrollBar::handle:horizontal{ background:%s; border-radius:4px;"
      " min-width:22px; }" % UI_BORDER_INPUT
    # Tooltips are a floating panel like any other.
    + " QToolTip{ background:%s; color:%s; border:1px solid %s; %s}"
      % (UI_FIELD_BG, UI_TEXT, UI_BORDER_INPUT, UI_FONT)
)

# The action bar, the view cube and the inspector are all QFrames floating on
# the same grid cell as the canvas, so they share one chrome treatment. Keeping
# the frame rule and the button rule separate lets each overlay append only the
# part it needs.
# Panel fills are scoped by object name, never by the bare QFrame type
# selector. A blanket `QFrame{ background: ... }` also matches the controls a
# panel contains -- QPlainTextEdit and QScrollArea are QFrame subclasses -- so
# the panel fill was painted over the text fields and made them
# indistinguishable from the background they sit on. Scoping to #name keeps a
# panel's fill on that panel.
OVERLAY_FRAME_QSS = (
    "#actionBar, #popover, #inspector, #viewSnaps{ background: %s;"
    " border: 1px solid %s; border-radius:6px; }" % (UI_PANEL_BG, UI_BORDER)
    # Frames that only group other widgets stay invisible.
    + " #barTools, #barCluster{ background:transparent; border:none; }"
)
OVERLAY_BUTTON_QSS = (
    " QPushButton{ background: %s; color:%s; border:1px solid %s;"
    " border-radius:3px; %s}" % (UI_FIELD_BG, UI_TEXT, UI_BORDER_INPUT, UI_FONT)
    + " QPushButton:hover{ background:#2b3a55; border-color:%s; }" % UI_BORDER_FOCUS
    + " QPushButton:checked{ background:#2b3a55; border-color:%s; }" % UI_ACCENT
    + " QPushButton:disabled{ background:#161b23; color:%s;"
      " border-color:#2b3340; }" % UI_TEXT_DISABLED
)
# Radios sitting directly in the bar rather than in a group box need their own
# rule: there is no surrounding frame to inherit a look from. The indicator
# styling is inherited from UI_QSS; only the bar's own look is added here.
OVERLAY_TOGGLE_QSS = (
    " QRadioButton{ color:%s; %s spacing:3px; background:transparent; }"
    % (UI_TEXT, UI_FONT)
    + " QRadioButton:disabled{ color:%s; }" % UI_TEXT_DISABLED
)
# A popover is a floating panel rather than a bar strip, so it gets a little
# more padding and a slightly lighter border to read as raised over the scene.
POPOVER_QSS = (
    "#popover{ background: %s; border: 1px solid #4a5a75;"
    " border-radius: 7px; }" % UI_PANEL_BG
)
# Tallest a popover may grow before it starts scrolling. Sized so the tallest
# migration target (Datasets / Series) stays usable on a 900px window.
POPOVER_MAX_H = 420


def apply_ui_font(app, family=UI_FONT_FAMILY, size_pt=UI_FONT_PT):
    """Make UI_FONT_FAMILY at UI_FONT_PT the application-wide font.

    Stylesheets that name their own font win over this, which is why
    UI_QSS repeats the family and the size in every rule. This covers
    everything else: bare labels, and any future widget that does not ship a
    stylesheet. Size is set here as well as in the QSS so that the two cannot
    drift apart -- a widget styled only by the application font would otherwise
    come out at a different size from one inside a panel.
    """
    from PySide6.QtGui import QFont

    font = QFont(app.font())
    font.setFamily(family)
    font.setPointSize(size_pt)
    font.setStyleHint(QFont.StyleHint.Monospace)
    font.setFixedPitch(True)
    app.setFont(font)
    return font


class Popover(QFrame):
    """A panel that drops below a bar trigger and dismisses on click-away.

    Parented to the canvas cell rather than to its trigger button, because a
    popover is routinely wider than the button that opens it and has to be
    allowed to overlap the scene. Sizing follows the hosted widget, clamped to
    the cell so a wide panel never hangs off the right edge.
    """

    def __init__(self, host, parent):
        super().__init__(parent)
        self.setObjectName("popover")
        # UI_QSS is repeated deliberately: this widget carries a
        # stylesheet, and the widgets it hosts must not depend on the
        # window's cascade reaching through it.
        self.setStyleSheet(UI_QSS + POPOVER_QSS + OVERLAY_BUTTON_QSS)
        self._trigger = None
        self.setAutoFillBackground(False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(7, 7, 7, 7)
        outer.setSpacing(0)
        # A tall host (Datasets/Series carries a text area plus a dynamic row
        # per saved series) would otherwise grow a panel taller than the window
        # and push its own controls off the bottom. Cap it and scroll instead.
        if host.sizeHint().height() > POPOVER_MAX_H:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setWidget(host)
            outer.addWidget(scroll)
        else:
            outer.addWidget(host)
        self.setVisible(False)

    def reposition(self):
        """Drop below the trigger, clamped inside the parent cell."""
        if self._trigger is None:
            return
        parent = self.parentWidget()
        below = self._trigger.mapTo(parent, QPoint(0, self._trigger.height()))
        want_w = self.sizeHint().width()
        want_h = self.sizeHint().height()
        x = min(max(0, below.x()), max(0, parent.width() - want_w))
        y = min(below.y(), max(0, parent.height() - want_h))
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


class VolumeWindow(QMainWindow):
    def __init__(self, engine, canvas=None, dataset_path=None):
        super().__init__()
        self.engine = engine
        self.canvas = canvas if canvas is not None else VolumeCanvas(engine)

        self.setWindowTitle("K(n) Explorer - Arithmetic Volume Engine")
        self.resize(1560, 900)
        # The authoritative stylesheet, set on the window so it cascades to
        # every child. Widgets that predate it and shipped no stylesheet of
        # their own (spin boxes, checkboxes, the plain-text field, the scroll
        # area) were inheriting the platform's light theme, which put black
        # text on near-white blocks in the middle of a dark UI.
        self.setStyleSheet(UI_QSS)
        # Authoritative point-size step; the bar's +/- buttons and the -/+ keys
        # all go through _set_size_index, so nothing else tracks this.
        self.size_index = POINT_SIZE_DEFAULT_INDEX
        # which carrier is open, so the picker can say so and a rebind can
        # carry the answer forward. Set before _build_ui, which reads it.
        self.dataset_path = dataset_path
        # Only one popover at a time: a second open panel would either overlap
        # the first or push the scene around, and the bar has room for one.
        # Initialised before _build_ui, which registers the popovers.
        self._popovers = []
        self._open_popover = None
        # The live mouse gesture, or None. One at a time, because the schema
        # gives each button its own action and a drag has to know which one it
        # is: see _on_schema_press.
        self._gesture = None
        self._build_ui()
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self.canvas.on_hover = self._on_hover
        self.canvas.events.mouse_move.connect(self._on_mouse_move)
        self._bind_mouse_schema()
        self.canvas.events.key_press.connect(self._on_key)
        self._update_base_label()

    def closeEvent(self, event):
        self.on_window_close()
        super().closeEvent(event)

    def _apply_view_mode(self, enabled):
        """The one place the view mode changes, whoever asked for it.

        Both entry points -- the bar's toggle and the F11 key -- reach this by
        going through the button (`click()` / the `toggled` signal), so they are
        equal by construction rather than by two functions agreeing. It applies
        three things together, because they are three views of one fact: the
        camera, the button's label, and the on-screen hint.
        """
        # Free fly answers the mouse itself (its camera is interactive), so a
        # half-finished orbit drag must not survive the switch.
        self._gesture = None
        self.canvas.set_fly_mode(bool(enabled))
        self._sync_mode_label()
        self.fly_hint.setVisible(bool(self.canvas.is_fly))

    def _sync_mode_label(self):
        """Put the live mode's name and help on the toggle, from VIEW_MODES.

        Read from the canvas rather than from the button, so there is one
        authority: the canvas's `is_fly` is what the rest of the engine asks
        (the schema's handlers bail on it, `set_fly_mode` is its only writer),
        so a label derived from the camera cannot describe a camera that is not
        there. The two cannot actually diverge today -- nothing else changes
        the mode -- so this is a statement about which flag is the source, not a
        behaviour a test can catch; a mutation that swapped in the button's
        checked state passes.
        """
        label, tip = VIEW_MODES[bool(self.canvas.is_fly)]
        self.mode_toggle.setText(label)
        self.mode_toggle.setToolTip(tip)

    def _build_ui(self):
        """One pane: the canvas, with every control floating on top of it.

        The 360px sidebar is gone. What used to be a column of group boxes is
        now the top action bar (direct controls plus popover triggers) with the
        rule field along the bottom, so the scene gets the full window width.
        """
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)

        view_area = QWidget()
        va = QGridLayout(view_area)
        va.setContentsMargins(0, 0, 0, 0)
        va.addWidget(self.canvas.native, 0, 0)
        # The bar shares the canvas's cell and floats over it (AlignTop, so it
        # fills the width and hugs the top). The camera cube rides inside the
        # bar: as a top-right corner widget of its own it would sit underneath
        # a full-width bar.
        self.bar = self._build_action_bar()
        va.addWidget(self.bar, 0, 0, alignment=Qt.AlignTop)
        self.insp = self._build_inspector()
        va.addWidget(self.insp, 0, 0, alignment=Qt.AlignBottom | Qt.AlignRight)
        # Bottom-left is the one corner of the cell no overlay is in: the bar
        # owns the whole top, the rule bar the bottom centre, the inspector the
        # bottom right. It shares the cell with them rather than taking a grid
        # row, because a row would resize the canvas -- and resizing the canvas
        # moves the camera, so the hint would jolt the view on the way in.
        self.fly_hint = self._build_fly_hint()
        va.addWidget(self.fly_hint, 0, 0, alignment=Qt.AlignBottom | Qt.AlignLeft)
        self.rule_bar = self._build_rule_bar()
        # The first focus refresh runs while the bar is still being assembled, so
        # the statistics label exists but is not populated. One call here leaves
        # the window complete when it first appears rather than blank until the
        # reader touches a control.
        self._refresh_selection_stats()
        # AlignHCenter matters: AlignBottom alone only pins the vertical edge
        # and leaves the bar at x=0.
        va.addWidget(self.rule_bar, 0, 0,
                     alignment=Qt.AlignBottom | Qt.AlignHCenter)
        # The inspector is raised explicitly, because all five overlays share
        # this one cell and so stack in the order they were added -- and the
        # rule bar is added last, which put it on top of the inspector. They
        # only meet on a narrow window (the rule bar is a fixed 620px centred,
        # the inspector 320px against the right edge, so they overlap below
        # roughly 1150px of width), but when they do, the rule bar wins and
        # takes the inspector with it. Same idiom as a popover's raise_.
        self.insp.raise_()
        root.addWidget(view_area, 1)

# The 15 class checkboxes are gone. They were not disjoint -- a point is
        # in 2.9 of them on average -- so unticking one usually left its points
        # selected by another, and what it changed reliably was their COLOUR
        # rather than the selection. The eight that anyone reached for are named
        # filters now (prime(), semiprime(), squarefree(), ...), the rest are
        # one line of rule away, and the rule field expresses all of them. The
        # Omega ramp is the colour scheme and does not depend on them.

        # View Mode goes straight into the bar as a segmented control, and each
        # button carries the coordinate system's own name rather than an index:
        # "Moment-Fibre" and "Separation" are what the geometry is called
        # everywhere else -- in this file, in filter_engine's PRESETS, in the
        # tooltips and in the tests. A button reading "1" makes the reader count
        # to find out which projection they are looking at. The name comes from
        # the engine, not from here, so the two cannot drift. The axis triple
        # still moves to the tooltip; the name is short enough to sit on the
        # button, which is the whole point of shortening it.
        self.mode_buttons = []
        names = self.engine.preset_names()
        labels = self.engine.preset_labels_list()
        for i, name in enumerate(names):
            btn = QRadioButton(name)
            btn.setToolTip("%d  %s\naxes: %s"
                           % (i + 1, name, " | ".join(labels[i])))
            btn.setChecked(i == self.engine.preset_idx)
            self.mode_buttons.append(btn)
        view_group = QButtonGroup(self)
        for btn in self.mode_buttons:
            view_group.addButton(btn)
            btn.toggled.connect(self._on_mode_choice)
        self.mode_cluster = self._add_bar_cluster(
            list(self.mode_buttons),
            "View mode: the three coordinates each mode plots. Also switch live "
            "with the number keys 1-%d." % len(names))

        # The three axis pickers override one axis of the active preset with
        # any numeric carrier field. A preset still selects all three axes at
        # once; picking here replaces one of them until the preset is switched
        # again, because set_preset clears every override (filter_engine
        # set_preset). The "preset" entry restores the preset's own column for
        # that axis. The engine owns the field list, so a column added to the
        # schema lands here without an edit.
        fields = self.engine.numeric_axis_fields()
        self.axis_pickers = []
        axis_widgets = []
        for idx, name in enumerate("XYZ"):
            combo = QComboBox()
            combo.addItem("preset", None)
            for key in fields:
                combo.addItem(key, key)
            want = self.engine.axis_keys()[idx]
            for r in range(combo.count()):
                if combo.itemData(r) == want:
                    combo.setCurrentIndex(r)
                    break
            # Fixed width: the longest field name would otherwise stretch the
            # bar and with it the window's minimum width, which is what the
            # geometry checks measure. The full name is in the tooltip.
            combo.setFixedWidth(84)
            combo.setToolTip(
                "Axis %s of the active view mode. Choosing a field overrides "
                "that axis on the preset; 'preset' restores the preset's own "
                "column. All currently numeric fields: %s."
                % (name, ", ".join(fields)))
            combo.currentIndexChanged.connect(
                lambda _i, ax=idx, cb=combo: self._on_axis_pick(ax, cb))
            self.axis_pickers.append(combo)
            axis_widgets += [QLabel(name), combo]
        self.axis_cluster = self._add_bar_cluster(
            axis_widgets,
            "The X, Y and Z axes of the active view mode. Each box lists every "
            "numeric carrier field; choosing one overrides that axis on the "
            "active preset, and 'preset' puts the preset's own column back. "
            "Switching the view mode resets all three to the new preset's axes.")

        # Which count the colour ramp encodes. It was a checkbox above the Omega level
        # picker and it is the one thing from that popover that survives: it
        # paints and does not filter, so there is no rule that replaces it. It
        # sits with the display modes below, which are the other two painting
        # decisions, so it is built before the cluster that holds all three.
        self.color_count_cb = QCheckBox("Colour by distinct primes (omega)")
        self.color_count_cb.setToolTip(
            "Which prime-factor count the colour ramp encodes.\n\n"
            "Unchecked (the default) colours by Omega, the total number of prime "
            "factors counting repeats: 8 = 2^3, 12 = 2^2*3 and 30 = 2*3*5 are all "
            "Omega 3 and share one colour, and so do any three factors however "
            "they are arranged.\n\n"
            "Checked colours by omega, the number of distinct primes, which "
            "separates those three into 1, 2 and 3 -- at the cost of collapsing "
            "8 = 2^3 and 4 = 2^2 onto one colour instead, since both have a "
            "single distinct prime.\n\n"
            "It changes the painting only: the rule field and the z axis are "
            "untouched. In the Separation view the z axis is Omega, so height "
            "and colour can show different counts there."
        )
        self.color_count_cb.setChecked(False)
        self.color_count_cb.toggled.connect(self._on_color_count)

        # Display Mode. There are exactly two renderings of ONE filter now, so
        # these radios say what each one does with it rather than naming an
        # interaction: Filter draws the selected points and nothing else,
        # Highlight draws them over a faint backdrop of everything else. The
        # filter itself is the same in both -- it is the engine's composed
        # expression -- so a control cannot mean one thing here and another
        # there, which is what the old Show/Highlight pair actually did.
        self.mode_showhide = QRadioButton("Focus")
        self.mode_showhide.setToolTip(
            "Focus mode: the reduced set is drawn normally and the highlighted "
            "points turn white. Points the filter excluded are not drawn.")
        self.mode_showhide.setChecked(True)
        self.mode_highlight = QRadioButton("Context")
        self.mode_highlight.setToolTip(
            "Context mode: the reduced set goes faint and the highlighted "
            "points shine over it. The faint layer is the reduced set, never "
            "the whole carrier.")
        display_group = QButtonGroup(self)
        display_group.addButton(self.mode_showhide)
        display_group.addButton(self.mode_highlight)
        self.display_cluster = self._add_bar_cluster(
            [self.mode_showhide, self.mode_highlight, self.color_count_cb],
            "How the points are painted. Focus shows the reduced set normally "
            "and turns the highlighted points white; Context fades the reduced "
            "set and lets them shine. What is selected comes from the rule "
            "field: filter() reduces, highlight() marks within the reduced set.")
        self.mode_showhide.toggled.connect(self._on_display_mode)
        self.mode_highlight.toggled.connect(self._on_display_mode)

        # Navigation: one control, the mode toggle between Regular and
        # Free-Fly. Pan and Reset used to sit beside it and both are gone, for
        # the same reason -- the mouse schema owns pan (right-drag, plus
        # Shift+left-drag), so a Pan toggle re-pointed the left button at a
        # gesture the schema had already given to rotation, and the reset it
        # duplicated is the Default camera button's job. A QCheckBox in a 30px
        # strip also wastes ~20px on the box and the gap, so it is a checkable
        # button.
        self.mode_toggle = QPushButton("")
        self.mode_toggle.setCheckable(True)
        # The label is the live mode, not the action, so the width comes from
        # the longer of the two words measured in the font actually installed.
        # Hard-coding it is what leaves a label clipped the day UI_FONT_PT
        # changes, and the "one font size" rule cannot hold if the pixels come
        # from somewhere else.
        fm = QFontMetrics(self.font())
        self.mode_toggle.setFixedWidth(
            max(fm.horizontalAdvance(t) for t, _ in VIEW_MODES.values()) + 14)
        self.mode_toggle.toggled.connect(self._apply_view_mode)
        self.nav_cluster = self._add_bar_cluster(
                        [self.mode_toggle],
            "Mouse schema: " + MOUSE_SCHEMA_SUMMARY
            + "  ·  WASD and the arrows pan relative to the view  ·  "
            "View (right of the bar): Top X/Y, Side Y/Z and Front X/Z each "
            "look straight at one coordinate plane, Default is the way back to "
            "the default angle (all four re-fit the zoom)  ·  "
            "Two view modes: Regular (this button, or " + MODE_TOGGLE_KEY
            + ") and Free-Fly (" + MODE_TOGGLE_KEY + " or " + MODE_EXIT_KEY
            + " leaves it)  ·  "
            "Free fly: hold the left mouse button to look around, WASD/arrows "
            "fly, Space ascends, Shift descends, wheel flies forward/back"
)
        self._sync_mode_label()

        # The Custom Rule is the last sidebar group, and the only one whose
        # shape suits a search bar: one free-text field that is typed into
        # continuously. It gets its own overlay, built in _build_ui above,
        # because the bar owns its line edit.

        fiber_box = QGroupBox("Fibre")
        fiber_box.setToolTip(
            "Two different things, both about one number's arithmetic fibre.\n\n"
            "Isocline: enter an integer N and it selects every n sharing N's "
            "exact rational K(n) -- the collision set, which is what the "
            "moment projection cannot separate.\n\n"
            "Power ray: enter a fibre such as {2^1, 3^1} and it selects the "
            "numbers whose exponents are a whole-number multiple of that "
            "fibre's, which is exactly the powers of its product: 6, 36, 216, "
            "1296... A ray only selects rows the loaded dataset already has; "
            "it never adds any."
        )
        fiber_layout = QVBoxLayout(fiber_box)

        iso_title = QLabel("Isocline  —  same exact K(n)")
        iso_title.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        fiber_layout.addWidget(iso_title)
        fiber_row = QHBoxLayout()
        self.fiber_spin = QSpinBox()
        # Minimum 0 with a special value, so the box opens reading "none" rather
        # than holding n_min. It used to start at 2, which is a real integer
        # and therefore read as a fibre that had already been chosen -- while
        # engine.fiber_mask was still None, so the box and the engine disagreed
        # about the state. A spin box cannot show a placeholder, but
        # setSpecialValueText is the Qt feature for exactly this: the value at
        # the minimum is displayed as text and is not a number you can act on.
        self.fiber_spin.setRange(0, min(self.engine.n_max, 2_147_483_647))
        self.fiber_spin.setSpecialValueText("none")
        self.fiber_spin.setValue(0)
        fiber_show = QPushButton("Show")
        fiber_show.clicked.connect(self._apply_fiber)
        fiber_clear = QPushButton("Clear")
        fiber_clear.clicked.connect(self._clear_fiber)
        fiber_row.addWidget(self.fiber_spin)
        fiber_row.addWidget(fiber_show)
        fiber_row.addWidget(fiber_clear)
        fiber_layout.addLayout(fiber_row)
        self.fiber_label = QLabel(
            "Pick an integer N to highlight all n sharing its exact rational K(n)."
        )
        self.fiber_label.setWordWrap(True)
        fiber_layout.addWidget(self.fiber_label)

        fib_sep = QLabel("Fibre sets  —  named, toggleable, filterable as in_fibre('name')")
        fib_sep.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        fiber_layout.addWidget(fib_sep)
        fib_row = QHBoxLayout()
        self.fib_name = QLineEdit()
        self.fib_name.setPlaceholderText("name")
        self.fib_name.setFixedWidth(84)
        self.fib_mode = QComboBox()
        self.fib_mode.addItem("Anywhere", "anywhere")
        self.fib_mode.addItem("Starts with", "starts")
        self.fib_mode.addItem("Ends with", "ends")
        self.fib_mode.addItem("Power ray", "ray")
        self.fib_mode.setToolTip(
            "The first three keep every exponent you type exact, and differ "
            "only in where the remaining primes may sit.\n\n"
            "Anywhere: the core appears anywhere in the factorisation, with a "
            "free tail on either side. {2^3, 3^3} gives 216, 1080, 1512, 2376, "
            "2808...  It excludes 2^4*3^3, because that contains {2^4, 3^3} and "
            "not {2^3, 3^3}.\n\n"
            "Starts with: the core is the prefix, so no prime may sit below its "
            "first one. {5, 7} gives 35, 385, 455, 665... but not 70 or 210. A "
            "core starting at 2 is trivially first, so this matches Anywhere "
            "for {2, 3}.\n\n"
            "Ends with: the mirror image, no prime above its last one. {5, 7} "
            "gives 35, 70, 105, 140, 210... but not 385. A core ending at 3 "
            "admits only 216 itself.\n\n"
            "Power ray: every n whose exponents are a whole-number multiple of "
            "this fibre's, which is the powers of its product. {2^1, 3^1} "
            "gives 6, 36, 216, 1296...  Exponents are divided by their gcd, so "
            "{2^2, 3^2} is the same ray as {2^1, 3^1}.")
        self.fib_text = QLineEdit()
        self.fib_text.setPlaceholderText("{2^3, 3^3}")
        self.fib_text.returnPressed.connect(self._add_fibre)
        fib_add = QPushButton("Add")
        fib_add.clicked.connect(self._add_fibre)
        fib_row.addWidget(self.fib_name)
        fib_row.addWidget(self.fib_mode)
        fib_row.addWidget(self.fib_text, 1)
        fib_row.addWidget(fib_add)
        fiber_layout.addLayout(fib_row)
        self.fib_label = QLabel(
            "Anywhere: the core appears somewhere, exponents exact.  Starts "
            "with: it is the prefix.  Ends with: it is the suffix.  Power ray: "
            "the powers of its product.")
        self.fib_label.setWordWrap(True)
        self.fib_label.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        fiber_layout.addWidget(self.fib_label)
        self.fib_dyn = QVBoxLayout()
        fiber_layout.addLayout(self.fib_dyn)
        self.fib_rows = {}
        for _name in list(self.engine.fibres):
            self._add_fibre_row(_name)

        ds_box = QGroupBox("Datasets / Series")
        ds_box.setToolTip(
            "Integer sets, from three sources: pasted here, saved by this tool, "
            "or simply a .txt file dropped into engine/series/.\n\n"
            "A dropped file is listed too, and loading it leaves the file "
            "alone -- it belongs to you, not to the store. The catalog below "
            "is the union of the folder and the manifest, so a set is never "
            "invisible because nothing recorded it."
        )
        self._ds_layout = QVBoxLayout(ds_box)
        self.base_label = QLabel()
        self.base_label.setWordWrap(True)
        self._ds_layout.addWidget(self.base_label)
        cat_title = QLabel("In engine/series/  —  pick one to load")
        cat_title.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        self._ds_layout.addWidget(cat_title)
        cat_row = QHBoxLayout()
        cat_read = QPushButton("Read folder")
        cat_read.setToolTip(
            "Rescan engine/series/ for .txt files. Files that appeared since "
            "the last scan are added to the list; nothing is loaded or deleted.")
        cat_read.clicked.connect(self._read_catalog)
        self._ds_layout.addLayout(cat_row)
        cat_row.addWidget(cat_read)
        self.catalog_dyn = QVBoxLayout()
        self._ds_layout.addLayout(self.catalog_dyn)
        self.catalog_rows = {}
        self.catalog_status = QLabel("")
        self.catalog_status.setWordWrap(True)
        self.catalog_status.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        self._ds_layout.addWidget(self.catalog_status)
        load_row = QHBoxLayout()
        load_btn = QPushButton("Add dataset file…")
        load_btn.clicked.connect(self._add_dataset_file)
        load_row.addWidget(load_btn)
        self._ds_layout.addLayout(load_row)

        # ---- the dataset picker ----------------------------------------
        ds_title = QLabel("Dataset")
        ds_title.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        self._ds_layout.addWidget(ds_title)
        self.ds_current = QLabel()
        self.ds_current.setWordWrap(True)
        self._ds_layout.addWidget(self.ds_current)
        pick_row = QHBoxLayout()
        ds_read = QPushButton("Read folder")
        ds_read.setToolTip(
            "Rescan the dataset folder for .csv files and check each one's "
            "columns. Filenames with spaces are renamed to dashes, and every "
            "rename is reported.")
        ds_read.clicked.connect(self._read_datasets)
        self._ds_layout.addLayout(pick_row)
        pick_row.addWidget(ds_read)
        self.ds_dyn = QVBoxLayout()
        self._ds_layout.addLayout(self.ds_dyn)
        self.ds_rows = {}
        self.ds_status = QLabel("")
        self.ds_status.setWordWrap(True)
        self.ds_status.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        self._ds_layout.addWidget(self.ds_status)
        self._read_datasets()
        self._set_ds_current_label()

        paste_label = QLabel("Paste integers to metricize as a named series:")
        paste_label.setWordWrap(True)
        self._ds_layout.addWidget(paste_label)
        self.ds_text = QPlainTextEdit()
        self.ds_text.setPlaceholderText(
            "whitespace/comma separated, e.g.  561, 1105 1729 2465 2821"
        )
        self.ds_text.setFixedHeight(66)
        self._ds_layout.addWidget(self.ds_text)
        name_row = QHBoxLayout()
        self.ds_name = QLineEdit()
        self.ds_name.setPlaceholderText("series name")
        add_btn = QPushButton("Add series")
        add_btn.clicked.connect(self._add_series)
        name_row.addWidget(self.ds_name, 1)
        name_row.addWidget(add_btn)
        self._ds_layout.addLayout(name_row)
        self.ds_status = QLabel(
            "Add a named set of integers: it becomes a toggleable layer, "
            "populates the space and is filterable in rules (in_series('name'))."
        )
        self.ds_status.setWordWrap(True)
        self._ds_layout.addWidget(self.ds_status)
        self.series_dyn = QVBoxLayout()
        self._ds_layout.addLayout(self.series_dyn)
        save_row = QHBoxLayout()
        save_btn = QPushButton("Save all")
        save_btn.clicked.connect(self._save_series)
        reload_btn = QPushButton("Reload saved")
        reload_btn.clicked.connect(self._load_series)
        save_row.addWidget(save_btn)
        save_row.addWidget(reload_btn)
        self._ds_layout.addLayout(save_row)
        self.series_rows = {}
        for name in list(self.engine.series):
            self._add_series_row(name)
        self._read_catalog()

        # Where each group lives. A popover group is *moved* off the canvas
        # cell's default layout, not copied: the group boxes are built
        # unattached above, so this only decides their parent.
        POPOVER_LABELS = {
            "Fibre": "Fibre",
            "Datasets / Series": "Data",
        }
        all_groups = (fiber_box, ds_box)
        self._build_userdata_section(ds_box)
        for group in all_groups:
            label = POPOVER_LABELS.get(group.title())
            if label is None:
                raise RuntimeError(
                    "group %r has no destination: with the sidebar gone it must "
                    "be in a popover, a bar cluster or its own overlay"
                    % group.title())
            self._add_popover(label, group, group.toolTip() or label)

        self._sync_preset_controls()
        self._restore_session()

    def _on_mouse_move(self, event):
        if event.button:
            return
        if getattr(event, "buttons", None):
            return
        if not hasattr(event, "pos"):
            return
        self.canvas.update_hover(event)

    def _build_action_bar(self):
        """Floating chrome strip across the top of the canvas.

        Point size is the first control migrated out of the sidebar: the 5-step
        named scale is a row of three widgets, not a 24-tick slider, so it
        costs ~120px of width instead of a whole group box.
        """
        bar = QFrame()
        bar.setObjectName("actionBar")
        bar.setStyleSheet(OVERLAY_FRAME_QSS + OVERLAY_BUTTON_QSS)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(6, 3, 6, 3)
        lay.setSpacing(5)

        self.size_minus = QPushButton("\u2212")
        self.size_minus.setFixedWidth(24)
        self.size_minus.setToolTip("smaller points  (-)")
        self.size_minus.clicked.connect(lambda: self._on_size_step(-1))
        self.size_value = QLabel()
        self.size_value.setAlignment(Qt.AlignCenter)
        self.size_value.setMinimumWidth(66)
        self.size_plus = QPushButton("+")
        self.size_plus.setFixedWidth(24)
        self.size_plus.setToolTip("bigger points  (+)")
        self.size_plus.clicked.connect(lambda: self._on_size_step(+1))
        for w in (self.size_minus, self.size_value, self.size_plus):
            lay.addWidget(w)
        self._sync_size_widgets()

        # Popover triggers go here, between the point size and the snaps.
        # A dedicated container means a new popover is just addWidget to its
        # layout, with no index arithmetic against the stretch below.
        self.bar_tools = QFrame()
        self.bar_tools.setObjectName("barTools")
        self.bar_tools.setStyleSheet(OVERLAY_BUTTON_QSS)
        self._bar_tools_layout = QHBoxLayout(self.bar_tools)
        self._bar_tools_layout.setContentsMargins(0, 0, 0, 0)
        self._bar_tools_layout.setSpacing(4)
        lay.addWidget(self.bar_tools)

        lay.addStretch(1)
        self.cube = self._build_view_snaps()
        lay.addWidget(self.cube)
        return bar

    def _add_bar_cluster(self, widgets, tooltip=""):
        """A borderless run of controls inside the bar, with no group box.

        The widgets passed in are the *same* radio buttons and checkboxes the
        sidebar used, so their signal connections, their exclusive QButtonGroups
        and _sync_preset_controls all keep working. Only the parent, the label
        text and the hint label change, which is what keeps a bar migration from
        introducing a second source of truth.
        """
        cluster = QFrame()
        cluster.setObjectName("barCluster")
        cluster.setStyleSheet(OVERLAY_BUTTON_QSS + OVERLAY_TOGGLE_QSS)
        row = QHBoxLayout(cluster)
        row.setContentsMargins(2, 0, 2, 0)
        row.setSpacing(1)
        for w in widgets:
            if w is None:
                continue
            w.setFixedHeight(22)
            row.addWidget(w)
        if tooltip:
            cluster.setToolTip(tooltip)
        self._bar_tools_layout.addWidget(cluster)
        return cluster

    def _add_popover(self, label, host, tooltip=""):
        """Give `host` a bar trigger and float it in a popover below the bar.

        `host` is an ordinary group box built by the sidebar code; this only
        decides where it lives, so migrating a group means moving it here, not
        rewriting it.
        """
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setToolTip(tooltip or label)
        btn.setFixedHeight(22)
        self._bar_tools_layout.addWidget(btn)

        pop = Popover(host, self.canvas.native.parentWidget())
        pop._trigger = btn
        btn.clicked.connect(lambda _=False, p=pop: self._toggle_popover(p))
        self._popovers.append(pop)
        return pop

    def _toggle_popover(self, pop):
        if self._open_popover is pop:
            self._close_popover()
        else:
            self._show_popover(pop)

    def _show_popover(self, pop):
        if self._open_popover is not None and self._open_popover is not pop:
            self._close_popover()
        pop._trigger.setChecked(True)
        pop.reposition()
        pop.show()
        pop.raise_()
        self._open_popover = pop

    def _close_popover(self):
        if self._open_popover is None:
            return
        self._open_popover.hide()
        if self._open_popover._trigger is not None:
            self._open_popover._trigger.setChecked(False)
        self._open_popover = None

    def eventFilter(self, obj, ev):
        """Dismiss an open popover on a click anywhere else."""
        if (self._open_popover is not None
                and ev.type() in (QEvent.MouseButtonPress,
                                  QEvent.MouseButtonRelease)):
            at = ev.globalPosition().toPoint()
            inside = self._open_popover.contains_global(at)
            if not inside and self._open_popover._trigger is not None:
                # rect(), not geometry(): same coordinate-space rule as
                # contains_global. mapFromGlobal is in the trigger's own
                # coordinates, so the test has to be against its rect.
                inside = self._open_popover._trigger.rect().contains(
                    self._open_popover._trigger.mapFromGlobal(at))
            if not inside:
                self._close_popover()
        return super().eventFilter(obj, ev)

    def _build_rule_bar(self):
        """Search-bar style rule field, floating bottom-centre over the scene.

        Replaces the old Custom Rule group box. The field is the point size
        control's opposite: continuous free text, so it wants width and a
        bottom-centre home rather than a trigger button. Status lives to the
        right of the field, because a rule that silently matches nothing is
        indistinguishable from one that failed to parse.
        """
        bar = QFrame()
        bar.setObjectName("ruleBar")
        bar.setStyleSheet(
            "#ruleBar{ background: %s; border: 1px solid %s;"
            " border-radius:15px; }" % (UI_PANEL_BG, UI_BORDER)
            + OVERLAY_BUTTON_QSS
            + " QLineEdit{ background:%s; border:1px solid %s;"
              " border-radius:3px; color:%s; %s}"
              % (UI_FIELD_BG, UI_BORDER_INPUT, UI_TEXT, UI_FONT)
            + " QLineEdit:focus{ border:2px solid %s; }" % UI_BORDER_FOCUS
        )
        row = QHBoxLayout(bar)
        row.setContentsMargins(12, 2, 8, 2)
        row.setSpacing(6)
        self.rule_edit = QLineEdit()
        self.rule_edit.setPlaceholderText(
            "rule:  Omega == 2 and K > 0.3  |  semiprime() and n % 4 in (1, 3)  |  "
            "phi_over_n > 0.5  |  sigma == 2*n"
        )
        self.rule_edit.setClearButtonEnabled(True)
        self.rule_edit.returnPressed.connect(self._apply_rule)
        self.rule_edit.textChanged.connect(self._schedule_rule)
        self._rule_timer = QTimer(self)
        self._rule_timer.setSingleShot(True)
        self._rule_timer.setInterval(250)
        self._rule_timer.timeout.connect(self._apply_rule)
        row.addWidget(self.rule_edit, 1)
        # Naming the current rule and keeping it. The body is whatever is in
        # the field, so there is no second text field to keep in step with the
        # first, and the name field is the only thing to fill in.
        self.macro_name_edit = QLineEdit()
        self.macro_name_edit.setPlaceholderText("name")
        self.macro_name_edit.setFixedWidth(96)
        self.macro_name_edit.returnPressed.connect(self._on_store_macro)
        self.macro_store_btn = QPushButton("+")
        self.macro_store_btn.setFixedSize(22, 22)
        self.macro_store_btn.setToolTip(
            "Store the rule in the field as a named filter, under the name "
            "beside it, so you can write it as name() from now on.\n\n"
            "The engine's own filters cannot be changed. If you want one "
            "differently, store it under another name.")
        self.macro_store_btn.clicked.connect(self._on_store_macro)
        row.addWidget(self.macro_name_edit, 0)
        row.addWidget(self.macro_store_btn, 0)
        self.rule_status = QLabel("")
        self.rule_status.setStyleSheet(
            "color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        # The composed query can be long, and it is the thing that makes the
        # filter legible, so it gets the room. It is still elided to a fixed
        # budget (see _set_focus_status) so a long free-text rule can never
        # squeeze the field the user is typing into.
        self.rule_status.setMinimumWidth(240)
        row.addWidget(self.rule_status, 0)
        # The help is a button on the bar rather than a menu item or a
        # keyboard-only shortcut, because the bar is the thing being explained:
        # a "?" beside the field is where a reader looks for "what can I type
        # here", and it is discoverable without knowing a key exists.
        self.rule_help_btn = QPushButton("?")
        self.rule_help_btn.setFixedSize(22, 22)
        self.rule_help_btn.setToolTip(
            "What this bar does and what it can be asked (%s). Every example in "
            "it is run by the test suite, so it cannot be out of date."
            % RULE_HELP_KEY_HELP)
        self.rule_help_btn.clicked.connect(self._on_rule_help)
        row.addWidget(self.rule_help_btn, 0)
        # Getting the selection out. A scatter tool that cannot produce a file
        # makes you read the screen: you can select 8,798 rows and get out one
        # hover at a time. The file carries the filter expression in its header,
        # so the numbers arrive with the query that produced them.
        self.rule_export_btn = QPushButton("export")
        self.rule_export_btn.setToolTip(
            "Write the current selection to a CSV. The filter expression, the "
            "carrier and the row count go into the header as comments, and the "
            "coordinates you are looking at are the first columns, so the file "
            "plots the way the view does.")
        self.rule_export_btn.clicked.connect(self._on_export_focus)
        row.addWidget(self.rule_export_btn, 0)
        bar.setFixedWidth(900)
        self._rule_debounce_ms = self._rule_timer.interval()
        return bar

    def _on_store_macro(self):
        """Keep the rule in the field as a named filter, usable at once.

        Written to macros/macros.json and registered in the same call, so
        `name()` works in the field the moment this returns -- no restart and no
        reload, which is the whole point of having a store rather than a
        constant.

        Every refusal is a message naming the reason, because define_macro
        refuses four different things (a reserved name, an engine macro, a body
        that is not an expression, a body calling something unknown) and a
        silent no would leave the user with a button that did nothing.
        """
        name = self.macro_name_edit.text().strip()
        body = self.rule_edit.text().strip()
        if not name:
            self._set_rule_status("give the filter a name first", False)
            return
        if not body:
            self._set_rule_status("there is no rule to store", False)
            return
        try:
            self.engine.define_macro(name, body)
        except ValueError as exc:
            self._set_rule_status(str(exc), False)
            return
        try:
            self.engine.save_macros()
        except OSError as exc:
            # The macro is live either way, and saying so is better than
            # pretending the store failed: the registry and the file are two
            # things, and only one of them failed.
            self._set_rule_status(
                "%s() works now, but macros.json was not written: %s"
                % (name, exc), True)
            return
        self.macro_name_edit.clear()
        self._set_rule_status("stored %s()" % name, True)

    def _on_export_focus(self):
        """Write the selection to a CSV the reader names.

        The default name carries the rule, so a second export does not silently
        overwrite the first and both are identifiable later. A rule with
        characters a filename should not carry is flattened, not rejected.
        """
        from session_store import export_focus

        base = "focus"
        text = (self.rule_edit.text() or "").strip()
        if text:
            safe = "".join(c if (c.isalnum() or c in "._-") else "_"
                           for c in text)[:48].strip("_")
            if safe:
                base = "focus_" + safe
        # Next to the carrier, so the export lands beside the data it came from
        # rather than wherever the window was opened.
        here = Path(self.dataset_path).parent if self.dataset_path else Path.cwd()
        path, _sel = QFileDialog.getSaveFileName(
            self, "Export the current selection", str(here / (base + ".csv")),
            "CSV (comma separated values)")
        if not path:
            return 0
        try:
            written = export_focus(self.engine, path)
        except Exception as exc:
            self._set_rule_status("export failed: %s" % exc, False)
            return 0
        self._set_rule_status("exported %d row%s to %s"
                              % (written, "" if written == 1 else "s",
                                 Path(path).name), written > 0)
        return written

    def _restore_session(self):
        """Reinstate the previous session's query and view state.

        A series and a fibre set already survive a restart, and the rule that
        ties them together did not -- so the most valuable thing in a session was
        the one thing thrown away, and ten minutes of work could not be picked up
        again.

        Every step is guarded. A session file is a convenience, not a dependency:
        a corrupt one, or a rule that no longer parses under a changed engine,
        must still leave a window that opens. Nothing here may raise, and nothing
        half-applies.
        """
        from session_store import load_session

        doc = load_session()
        if not doc:
            return False
        engine = self.engine
        try:
            if doc.get("dataset") and self.dataset_path and \
                    Path(doc["dataset"]).name != Path(self.dataset_path).name:
                # The saved query was written against a different carrier, whose
                # columns may not mean the same thing there. Applying it would
                # make the rule bar a query about numbers not on screen.
                return False
            if "color_count" in doc:
                engine.set_color_count(doc["color_count"])
                self.color_count_cb.blockSignals(True)
                self.color_count_cb.setChecked(engine.color_count_key() == "omega")
                self.color_count_cb.blockSignals(False)
            if "preset_idx" in doc:
                engine.set_preset(int(doc["preset_idx"]))
            if doc.get("highlight"):
                engine.set_highlight_mode(True)
        except Exception:
            return False
        for i, btn in enumerate(self.mode_buttons):
            btn.setChecked(i == engine.preset_idx)
        self.mode_highlight.setChecked(engine.highlight_mode)
        # The rule is checked against the engine BEFORE the user datasets go
        # back in, so a session that names a field from a file which has since
        # been deleted is refused whole rather than restored as a rule that
        # cannot parse. Re-apply the files, then re-check the rule: the two
        # orderings are not equivalent, and only the second one is correct.
        self._apply_session_userdata(doc.get("userdata") or [])
        text = doc.get("rule_text") or ""
        if text and engine.evaluate_rule(text) is None:
            self._set_rule_status("invalid rule", False)
            return False
        if text:
            self.rule_edit.setText(text)
        self._refresh_focus()
        return True

    def _apply_session_userdata(self, names):
        """Re-apply the user datasets the last session had applied.

        Tick the row rather than calling set_user_columns, so the folder is read
        the same way either way and a file that has since been deleted un-ticks
        itself instead of raising.
        """
        wanted = {str(n) for n in names}
        for name, row in list(self.ud_rows.items()):
            row["cbox"].setChecked(name in wanted)

    def _save_session(self):
        """Record the query and view state. Never raises; a session is a nicety."""
        try:
            from session_store import save_session
            save_session(self.engine, {
                "dataset": self.dataset_path or "",
                # Which user datasets were applied. The files are found by
                # scanning the folder, so without this a session that had three
                # columns loaded came back with none -- the same loss a series
                # used to suffer.
                "userdata": list(self.engine.user_dataset_names()),
            })
        except Exception:
            pass

    def _on_rule_help(self):
        """Open the help for the bar, built from the engine as it stands.

        The content is generated per open rather than once at startup, because
        half of it is the current session's state: which series and fibre sets
        exist, what each class currently holds, and what the carrier cannot
        expose. A help screen written once at launch would describe a different
        session by the time it was needed.
        """
        from rule_help import build_dialog

        dlg = build_dialog(self.engine, self, debounce_ms=self._rule_debounce_ms)
        self.rule_help_dialog = dlg      # kept alive, so Escape can close it
        dlg.exec()

    def _set_rule_status(self, text, ok):
        self.rule_status.setText(text)
        self.rule_status.setStyleSheet(
            "color:%s; %s" % (UI_OK if ok else UI_ERR, UI_FONT))

    def _refresh_focus(self):
        """Redraw for the current filter and republish the composed query.

        Every control routes through here. The canvas needs the rule text and
        the status line needs the composed expression, and a control that
        redrew without republishing would leave the status describing a filter
        that is no longer on screen.
        """
        self.canvas.refresh(self.rule_edit.text())
        self._set_focus_status()

    # How wide the composed query may be before it is elided. The rule bar is a
    # fixed 900px and the field takes the rest, so this bounds the label rather
    # than the layout.
    FOCUS_STATUS_MAX_PX = 460

    def _set_focus_status(self, ok=True):
        """Show the composed query and how many points it selects.

        The engine keeps the whole filter as one expression (see
        FilterEngine.focus_expression), and this is where it is made visible.
        Without it, a filter built from six controls has no single place to
        be read, which is what made the old arrangement feel unpredictable: you
        could not see what you had actually asked for, only the effect of it.

        When it is too long for the line, the *generated* part is elided and the
        tail is kept whole. The tail carries the free-text rule and the count,
        which are the two things a reader needs and the two a middle elision
        would swallow: eliding the middle lost the rule exactly when the filter
        was most composed, which is when it is most worth reading.
        """
        m = self.engine.focus_mask()
        if m is None:
            self._set_rule_status("invalid rule", False)
            return
        hits = int(m.sum())
        generated, rule = self.engine.describe_focus_parts()
        if not generated and not rule:
            generated = "nothing selected"
        tail = ("  and  " + rule if rule else "") + \
               "  ->  %d point%s" % (hits, "" if hits == 1 else "s")
        from PySide6.QtGui import QFontMetrics
        fm = QFontMetrics(self.rule_status.font())
        budget = self.FOCUS_STATUS_MAX_PX
        tail_w = fm.horizontalAdvance(tail)
        if fm.horizontalAdvance(generated) + tail_w > budget:
            # elide only the generated part, and only as far as needed
            room = max(60, budget - tail_w)
            generated = fm.elidedText(generated, Qt.ElideRight, room)
        self._set_rule_status(generated + tail, hits > 0)
        self._refresh_selection_stats()
        # Saved on every focus change, not on a "save" action: a session file that
        # only exists once you remember to write it does not exist. A few hundred
        # bytes.
        self._save_session()


    def _build_view_snaps(self):
        """Camera cluster: one button per coordinate plane, plus Home.

        This used to be a 3x3 cube floating in the top-right corner. Inside a
        full-width bar its three rows made the whole bar 84px tall, which is a
        poor trade against the canvas, so the buttons lay out as a single row
        and the bar stays a thin strip.
        """
        frame = QFrame()
        frame.setObjectName("viewSnaps")
        # Transparent: the action bar already draws the chrome, so a second
        # bordered frame nested inside it would double the outline.
        frame.setStyleSheet(OVERLAY_BUTTON_QSS)
        row = QHBoxLayout(frame)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(3)
        # Uniform width from the longest label, measured in the font actually
        # installed. Hard-coding it is what leaves a label clipped the day
        # UI_FONT_PT changes; the "one font size" rule in UI_RULES.md cannot
        # hold if the pixels come from somewhere else.
        fm = QFontMetrics(self.font())
        width = max(fm.horizontalAdvance(n) for n in VIEW_CUBE) + 14
        for name, (az, elev) in VIEW_CUBE.items():
            btn = QPushButton(name)
            btn.setFixedSize(width, 22)
            btn.setToolTip("%s: %s" % (name, VIEW_CUBE_HELP[name]))
            btn.clicked.connect(
                lambda _=False, a=az, e=elev: self._on_cube_view(a, e))
            row.addWidget(btn)
        return frame

    def _build_fly_hint(self):
        """The one-line reminder shown only while free-fly is live.

        The mode is a place you can get stuck in -- the cursor is free, so
        nothing on screen says "you are flying" except this -- and the way out
        is a key, so the key has to be on screen. Mouse-transparent, because an
        overlay that eats clicks in the corner is worse than the confusion it
        prevents, and the same reason the inspector is.
        """
        frame = QFrame()
        frame.setObjectName("flyHint")
        frame.setStyleSheet(
            OVERLAY_FRAME_QSS
            + " #flyHint QLabel{ color:%s; %s}" % (UI_TEXT_DIM, UI_FONT)
        )
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(8, 2, 8, 2)
        self.fly_hint_label = QLabel(frame)
        self.fly_hint_label.setText(FLY_HINT_TEXT)
        self.fly_hint_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        lay.addWidget(self.fly_hint_label)
        frame.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        frame.setVisible(False)
        return frame

    def _build_inspector(self):
        frame = QFrame()
        frame.setObjectName("inspector")
        frame.setStyleSheet(
            OVERLAY_FRAME_QSS
            + " #inspector QLabel{ color:%s; %s}" % (UI_TEXT_STRONG, UI_FONT)
        )
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(8, 5, 8, 5)
        lay.setSpacing(2)
        self.insp_label = QLabel(frame)
        self.insp_label.setText("Move cursor over a point.")
        self.insp_label.setWordWrap(True)
        self.insp_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        lay.addWidget(self.insp_label)
        # Below the point readout, the *selection's* shape: how many rows, and
        # where each on-screen coordinate sits among them. The upper label answers
        # "what is this dot"; this one answers "what did I just select", which
        # nothing on screen said before -- the status line gives a count and the
        # bar is already at its width budget.
        self.insp_stats = QLabel(frame)
        self.insp_stats.setWordWrap(True)
        self.insp_stats.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.insp_stats.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        lay.addWidget(self.insp_stats)
        frame.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        frame.setMaximumWidth(320)
        return frame

    def _refresh_selection_stats(self):
        """Redraw the selection's shape. Once per focus change, not per move.

        Deliberately not routed through _refresh_focus: it is derived *from* the
        focus, so recomputing the focus to display it would be circular, and it is
        five medians over a masked column rather than a mask.
        """
        if not hasattr(self, "insp_stats"):
            return
        try:
            stats = self.engine.focus_statistics()
        except Exception:
            self.insp_stats.setText("")
            return
        total = len(self.engine.n)
        lines = ["selected %s of %d" % ("{:,}".format(stats["count"]), total)]
        for key, label in zip(self.engine.preset_columns(),
                              self.engine.preset_labels()):
            trip = stats.get(key)
            if trip is None:
                continue
            lo, med, hi, mean, _sd = trip
            lines.append("%s: %.4g .. %.4g  (median %.4g, mean %.4g)"
                         % (label, lo, hi, med, mean))
        trip = stats.get("colour_count")
        if trip is not None:
            lo, med, hi, _mean, _sd = trip
            lines.append("%s (colour): %g .. %g  (median %.4g)"
                         % (self.engine.color_count_key(), lo, hi, med))
        self.insp_stats.setText("\n".join(lines))

    def _on_cube_view(self, az, elev):
        if self.canvas.is_fly:
            self.canvas.aim_fly(az, elev)
            return
        cam = self.canvas.camera
        cam.azimuth = az
        cam.elevation = elev
        cam.roll = 0.0
        self.canvas.reset_view()

    def _pan_vector(self, ds):
        """The 3-vector a screen displacement of `ds` pixels is worth.

        `ds` is in *pixel* convention: `ds[0] > 0` moves the content right,
        `ds[1] > 0` moves the content down. Split out from `_pan_screen` so the
        schema's right-drag can apply the *total* displacement since the press
        instead of adding it again on every move event.
        """
        cam = self.canvas.camera
        ds = np.asarray(ds, dtype=float)
        w, h = self.canvas.size
        wpp = cam.scale_factor / float(min(w, h))
        dist = -ds * wpp
        dist = np.array([dist[0], -dist[1]])
        return np.array(cam._dist_to_trans(dist), dtype=float)

    def _pan_screen(self, ds):
        """Move the camera by a screen displacement -- the keys' pan."""
        if self.canvas.is_fly:
            return
        vec = self._pan_vector(ds)
        if not vec.any():
            return
        cx, cy, cz = self.canvas.camera.center
        self.canvas.camera.center = (cx + vec[0], cy + vec[1], cz + vec[2])

    def _pan_to(self, center, ds):
        """Put the camera's centre at `center` plus the displacement `ds`.

        Anchored at the press, like every other schema action: the drag's total
        is applied once per move rather than accumulated onto the last one.
        """
        self.canvas.camera.center = tuple(
            np.asarray(center, dtype=float) + self._pan_vector(ds))

    # ---- the mouse-button schema (MOUSE_SCHEMA above; UI_RULES.md §7) ------

    def _bind_mouse_schema(self):
        """Route the declared schema from the canvas, in one place.

        Connected to the *canvas* and not to the viewbox, and with the orbit
        camera's own bindings switched off (see VolumeCanvas.__init__). Two
        reasons, both of them about who is allowed to answer the mouse:

        - vispy only forwards a viewbox event when something was picked under
          the pointer, so a schema routed through the viewbox works over the
          point cloud and nowhere else. A drag that starts over empty canvas
          has to behave like one that starts over a point.
        - vispy's own turntable bindings are not this schema: it zooms on
          right-drag, which the schema gives to pan. Overriding the event
          afterwards cannot fix that, because the scene delivery rewrites
          `handled` on the way out.

        Every handler is connected "first" so it runs before the canvas's own
        hover pick-up, which is what keeps a drag from also hovering points.
        """
        events = self.canvas.events
        events.mouse_press.connect(self._on_schema_press, position="first")
        events.mouse_move.connect(self._on_schema_move, position="first")
        events.mouse_release.connect(self._on_schema_release, position="first")
        events.mouse_wheel.connect(self._on_schema_wheel, position="first")
        # A touchpad pinch is the same continuous zoom as a wheel-button drag.
        # It only arrives at the viewbox, and only over a picked visual, so it
        # is a bonus on top of the schema rather than part of it.
        pinch = getattr(self.canvas.view.events, "gesture_zoom", None)
        if pinch is not None:
            pinch.connect(self._on_schema_pinch, position="first")

    def _schema_action(self, button, modifiers):
        """Action the schema gives this button, or None if it has no binding."""
        action = MOUSE_SCHEMA_BY_BUTTON.get(button)
        if action is None:
            return None
        # Shift is the one alias the table does not own: it re-points the left
        # button from rotation to pan. keys.SHIFT rather than the string
        # "shift", because vispy hands over Key objects and Key's equality is
        # case-insensitive, so this one test covers both a real modifier and a
        # plain one.
        if button == 1 and keys.SHIFT in modifiers:
            return "pan"
        return action

    @staticmethod
    def _zoom_scale(value):
        """Clamp a scale factor into the volume's zoomable range."""
        return float(min(max(float(value), ZOOM_SCALE_MIN), ZOOM_SCALE_MAX))

    def _on_schema_press(self, event):
        if self.canvas.is_fly:
            return
        button = getattr(event, "button", None)
        held = getattr(event, "buttons", ()) or ()
        if self._gesture is not None:
            if self._gesture["button"] in held:
                # Its button is still down, so it owns the mouse: a second
                # button pressed alongside it is ignored rather than allowed to
                # hand the camera a second action mid-drag.
                return
            # Its button is gone, so the release never reached us -- the window
            # lost focus mid-drag, say. Start the new gesture from its own
            # anchor instead of continuing a stale one, which would jump the
            # camera by however far the pointer travelled in between.
            self._gesture = None
        action = self._schema_action(button, getattr(event, "modifiers", ()) or ())
        if action is None:
            return
        cam = self.canvas.camera
        # Anchor everything on the camera state at the press, so each move
        # recomputes from the start of the drag rather than accumulating. That
        # is what makes a zoom exactly reversible: dragging back returns the
        # scale factor to the value it had when the button went down.
        self._gesture = {
            "action": action,
            "button": button,
            "pos": np.asarray(event.pos, dtype=float),
            "azimuth": float(cam.azimuth),
            "elevation": float(cam.elevation),
            "scale": float(cam.scale_factor),
            "center": tuple(float(c) for c in cam.center),
        }

    def _on_schema_move(self, event):
        gesture = self._gesture
        if gesture is None or self.canvas.is_fly:
            return
        if gesture["button"] not in (getattr(event, "buttons", ()) or ()):
            # The gesture's button is no longer down, so this move is not part
            # of it. Anything else still held is a separate press that was
            # ignored while the first one was live.
            self._gesture = None
            return
        d = np.asarray(event.pos, dtype=float) - gesture["pos"]
        cam = self.canvas.camera
        action = gesture["action"]
        if action == "rotate":
            cam.azimuth = gesture["azimuth"] - ROTATE_DEG_PER_PX * float(d[0])
            cam.elevation = gesture["elevation"] + ROTATE_DEG_PER_PX * float(d[1])
            return
        if action == "pan":
            self._pan_to(gesture["center"], d)
            return
        # "zoom-drag": exponential in the pixels dragged, so the response is
        # continuous rather than quantised into notches. Dragging up (negative
        # dy) shrinks the scale factor, which is zoom in.
        cam.scale_factor = self._zoom_scale(
            gesture["scale"] * np.exp(ZOOM_DRAG_PER_PX * float(d[1]))
        )

    def _on_schema_release(self, event):
        if (self._gesture is not None
                and getattr(event, "button", None) == self._gesture["button"]):
            self._gesture = None

    def _on_schema_wheel(self, event):
        """The wheel's zoom is stepped, one notch per click.

        Notched and stepped are the same thing, and that is the whole
        difference from the wheel-button drag: this one moves by a fixed factor
        per click, so it can be repeated by count, while the drag moves by a
        rate and is therefore continuous.
        """
        if self.canvas.is_fly:
            return
        cam = self.canvas.camera
        notches = float(np.asarray(event.delta, dtype=float)[1])
        if not notches:
            return
        cam.scale_factor = self._zoom_scale(
            float(cam.scale_factor) * ZOOM_NOTCH ** (-notches)
        )

    def _on_schema_pinch(self, event):
        """A touchpad pinch is the fractionless zoom, driven by its own scale."""
        if self.canvas.is_fly:
            return
        self.canvas.camera.scale_factor = self._zoom_scale(
            float(self.canvas.camera.scale_factor) * (1.0 - float(event.scale))
        )

    def _on_key(self, event):
        name = getattr(getattr(event, "key", None), "name", None) or str(getattr(event, "key", ""))
        # Normalise a single character to lower case, and this is not tidiness.
        # vispy's Qt backend translates a printable key with chr(<Qt code>),
        # and its KEYMAP holds modifiers, arrows, navigation and function keys
        # but *no letters* -- so pressing "a" arrives as Key('A'). A table
        # written in lower case then never matches, and the symptom is that WASD
        # does nothing in Regular mode while it flies perfectly well in
        # Free-Fly, because vispy's own FlyCamera keymap is written in UPPER
        # case ('W', 'A', 'S', 'D') and so does match. Two tables, opposite
        # cases, and only one of them worked. Normalising here is one line and
        # cannot drift the way a table of upper-case keys would.
        if len(name) == 1:
            name = name.lower()
        # The two mode keys are handled before the free-fly bail-out, because
        # they are the way in and out of free-fly and so have to work there.
        if name == MODE_TOGGLE_KEY:
            # Through the button, so the key and the button are the same action
            # rather than two actions that agree: click() toggles the checkable
            # button, whose toggled signal lands in _apply_view_mode.
            self.mode_toggle.click()
            return
        if name == MODE_EXIT_KEY:
            self._on_escape()
            return
        # F1, like the mode key, is handled before the free-fly bail-out: help
        # is a question about the engine rather than about the current camera,
        # so it should answer in either view mode.
        if name == RULE_HELP_KEY:
            self._on_rule_help()
            return
        if name == PICK_CYCLE_KEY:
            # Before the free-fly bail-out, like the help key: it is a question
            # about the picture, not the camera. With a single point under the
            # cursor it is a no-op, which is the common case and must not flash
            # the readout.
            if self.canvas.cycle_pick(1) is not None:
                return
        if name == "shift+%s" % PICK_CYCLE_KEY:
            if self.canvas.cycle_pick(-1) is not None:
                return
        if self.canvas.is_fly:
            return
        if name in "0123456789" and name.strip():
            self._apply_preset(int(name) - 1)
            return
        # Point size. Vispy names ASCII keys by their character, so the
        # keypad/shift forms arrive as the literal "+"; "=" is accepted as an
        # unshifted alias for layouts that do not map it.
        if name in ("-", "−"):
            self._on_size_step(-1)
            return
        if name in ("+", "="):
            self._on_size_step(+1)
            return
        step = 0.04 * self.canvas.size[1]
        # WASD *and* the arrows, as two names for one table, both lower case --
        # see the normalisation at the top of this method for why the case is
        # the engine's business and not the table's. The arrows were retired
        # here and are back: they are what a hand expects to pan with, and a
        # mode where one key pans and its twin does nothing is a mode people
        # learn by pressing both and concluding the keyboard is broken. The
        # signs are the ones the mouse drag needs -- positive x moves the
        # content right, so "a" (left) is +x. See UI_RULES.md section 6.
        table = {
            "a": (step, 0.0), "d": (-step, 0.0),
            "w": (0.0, step), "s": (0.0, -step),
            "Left": (step, 0.0), "Right": (-step, 0.0),
            "Up": (0.0, step), "Down": (0.0, -step),
        }
        v = table.get(name)
        if v is None:
            return
        self._pan_screen(v)

    def _on_escape(self):
        """Escape, in the order things should give way.

        Free-fly first, because in free-fly Escape is the advertised way out
        and the mode is the thing the user most wants to change. Then a popover,
        which is a panel the user opened. Then the window: vispy used to bind
        Escape to `close` on the canvas, and dropping that binding (F11 had to
        be reclaimed for the mode toggle) should not silently remove the
        shortcut people already know.
        """
        if self.canvas.is_fly:
            self.mode_toggle.click()
        elif self._open_popover is not None:
            self._close_popover()
        else:
            self.close()


    def _on_hover(self, info):
        """Render the inspector. One layout, no per-mode branch.

        Every key is unconditional, which is the point: the payload is
        mode-independent by construction (see VolumeCanvas.format_point), so a
        branch here could only ever be a second way for the two views to drift
        apart again. The factors appear once, as the fibre -- the payload also
        carries the dataset's raw `factorization` string, and printing that too
        would show the same primes in two encodings on adjacent lines.
        """
        if info is None:
            self.insp_label.setText("Move cursor over a point.")
            return
        lines = [
            "n = %d" % info["n"],
            "fibre F(n) = %s" % info["fibre"],
            "K(n) = %s  (%.8f)" % (info["K_exact"], info["K"]),
            "M1 = ln n = %.8f" % info["M1"],
            "M2 = %.8f" % info["M2"],
            "Omega = %d, omega = %d" % (info["Omega"], info["omega"]),
        ]
        # The arithmetic, on two lines: queryable before this, but only readable
        # by typing a rule and reading the status line back.
        arith = info.get("arithmetic") or {}
        if arith:
            lines.append("tau = %d, phi = %d, sigma = %d, rad = %d"
                         % (arith.get("tau", 0), arith.get("phi", 0),
                            arith.get("sigma", 0), arith.get("rad", 0)))
            lines.append("phi/n = %.6f, sigma/n = %.6f, max exp = %d, "
                         "primes %d..%d"
                         % (arith.get("phi_over_n", 0.0),
                            arith.get("sigma_over_n", 0.0),
                            arith.get("max_exponent", 0),
                            arith.get("smallest_prime_factor", 0),
                            arith.get("largest_prime_factor", 0)))
        lines.append("tags: %s" % info["tags"])
        # How many points share this pixel. The 3D-to-2D screen projection is not
        # injective -- the selftest proves M1 is injective in *data* space, which
        # says nothing about two points landing on one pixel, and on a dense cloud
        # they do: a single hover in the 1M carrier was measured at 9081 points
        # inside the radius. Reporting the nearest as "the" point without saying
        # so is a lie about a picture the reader cannot see into, so the count is
        # stated and the stack can be stepped.
        stack = list(getattr(self.canvas, "_pick_ambiguity", ()) or ())
        if len(stack) > 1:
            here = self.canvas._hovered_idx
            which = stack.index(here) + 1 if here in stack else 1
            lines.append("%d points here (%d of %d shown, within %d px) -- %s to "
                         "step" % (len(stack), which, len(stack),
                                   int(PICK_RADIUS_PX), PICK_CYCLE_KEY_HELP))
        self.insp_label.setText("\n".join(lines))

    def _on_display_mode(self, *_):
        self.engine.set_highlight_mode(self.mode_highlight.isChecked())
        self._refresh_focus()
        self.canvas.reset_view()

    def _apply_fiber(self):
        n_val = self.fiber_spin.value()
        if n_val < 2:
            # "none" is not an integer to look up; it is the absence of a
            # choice, so it clears rather than reporting 0 as missing.
            self._clear_fiber()
            return
        if self.engine.set_fiber(n_val):
            mem = self.engine.fiber_members
            shown = ", ".join(str(x) for x in mem[:30])
            extra = "" if len(mem) <= 30 else " ...(+%d more)" % (len(mem) - 30)
            self.fiber_label.setText(
                "K-fiber of N=%d: %d member(s) -> %s%s"
                % (self.engine.fiber_n, self.engine.fiber_size, shown, extra)
            )
        else:
            self.fiber_label.setText("n = %d is not in the dataset." % n_val)
        self._refresh_focus()

    def _clear_fiber(self):
        self.engine.clear_fiber()
        self.fiber_label.setText(
            "Pick an integer N to highlight all n sharing its exact rational K(n)."
        )
        self._refresh_focus()

    @staticmethod
    def _destroy_row(parent, row):
        """Detach a nested row layout and everything in it, completely.

        PySide6 has no removeLayout, and removeWidget on the *parent* does not
        reach widgets that live inside a nested row layout. Removing a series
        therefore left its four widgets in the layout: the row still occupied
        vertical space and still had a working checkbox wired to a series that
        no longer existed. The dict said the row was gone; the window said
        otherwise.

        Take the item out of the parent, then reparent every widget to None and
        schedule it for deletion. Reparenting is what detaches it from the row
        layout, and deleteLater is what actually frees it. The widgets are
        collected by walking the items, because PySide6's QLayout has no
        widgets() helper and item.widget() is the only accessor it offers.
        """
        for i in range(parent.count()):
            if parent.itemAt(i).layout() is row:
                parent.takeAt(i)
                break
        for i in range(row.count()):
            w = row.itemAt(i).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        row.deleteLater()

    # ---- fibre sets ------------------------------------------------------

    def _add_fibre(self, name=None, text=None, mode=None):
        """Define a fibre set from the name, mode and fibre fields, and add a row.

        A fibre that will not parse is reported in the label and nothing is
        stored: a set silently defined from a mis-read string selects some other
        number's family, which is the hardest kind of wrong answer to notice.
        """
        name = str(name if name is not None else self.fib_name.text()).strip()
        text = str(text if text is not None else self.fib_text.text()).strip()
        if mode is None:
            mode = self.fib_mode.currentData()
        if not name:
            self.fib_label.setText("Give the set a name first.")
            return False
        if not text:
            self.fib_label.setText("Enter a fibre, e.g. {2^3, 3^3}.")
            return False
        try:
            rec = self.engine.set_fibre(name, text, mode=mode)
        except ValueError as exc:
            self.fib_label.setText("Not a fibre: %s" % exc)
            return False
        if rec["mode"] == "ray":
            detail = "base %d, %d of %d terms in this dataset" % (
                rec["base"], rec["size"], rec["term_count"])
        else:
            detail = "core %d, %d member(s) in this dataset" % (
                rec["core"], rec["size"])
        self.fib_label.setText("%s: %s%s"
                               % (name, detail,
                                  "" if rec["size"] else "  (none)"))
        self.fib_name.clear()
        self.fib_text.clear()
        self._add_fibre_row(name)
        self._refresh_focus()
        return True

    def _remove_fibre(self, name):
        self.engine.remove_fibre(name)
        row = self.fib_rows.pop(name, None)
        if row is not None:
            self._destroy_row(self.fib_dyn, row["row"])
        self._refresh_focus()

    def _toggle_fibre(self, name, on):
        self.engine.toggle_fibre(name, on)
        self._refresh_focus()

    def _add_fibre_row(self, name):
        if name in self.fib_rows:
            return
        rec = self.engine.fibres.get(name)
        if rec is None:
            return
        colour = self.engine.fibre_colors.get(name,
                                             np.array([1.0, 0.45, 0.85]))
        row = QHBoxLayout()
        btn = QPushButton("\u25a0")
        btn.setFixedSize(26, 22)
        btn.setStyleSheet(
            "QPushButton{ border:none; color:%s; font-weight:bold; %s}"
            % (_qcolor(colour), UI_FONT)
        )
        btn.clicked.connect(lambda _=False, n=name: self._pick_fibre_color(n))
        cbox = QCheckBox(name)
        cbox.setChecked(self.engine.fibre_visible.get(name, True))
        cbox.toggled.connect(lambda on, n=name: self._toggle_fibre(n, on))
        # The mode is shown in the row, not just remembered in the store: the
        # four answer different questions over the same syntax, and a list that
        # did not say which was which would be unreadable.
        kind = QLabel(FIBRE_KIND.get(rec["mode"], rec["mode"]))
        kind.setFixedWidth(38)
        kind.setToolTip(FIBRE_KIND_TIPS.get(rec["mode"], ""))
        kind.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        count = QLabel(self.engine.fibre_summary(name))
        count.setFixedWidth(58)
        if rec["mode"] == "ray":
            count.setToolTip("%d of %d terms are in this dataset; a fibre set "
                             "only selects rows that exist"
                             % (rec["size"], rec["term_count"]))
        else:
            count.setToolTip("%d member(s): %s" % (rec["size"],
                                                    FIBRE_COUNT_TIPS[rec["mode"]]))
        count.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        rm = QPushButton("\u2715")
        rm.setFixedSize(22, 22)
        rm.clicked.connect(lambda _=False, n=name: self._remove_fibre(n))
        row.addWidget(btn)
        row.addWidget(cbox, 1)
        row.addWidget(kind)
        row.addWidget(count)
        row.addWidget(rm)
        self.fib_dyn.addLayout(row)
        self.fib_rows[name] = {"row": row, "btn": btn, "cbox": cbox,
                               "kind": kind, "count": count, "rm": rm}

    def _refresh_fibre_rows(self):
        """Re-read every row's count, e.g. after a dataset switch."""
        for name, row in self.fib_rows.items():
            if name in self.engine.fibres:
                row["count"].setText(self.engine.fibre_summary(name))

    def _pick_fibre_color(self, name):
        cur = np.clip(np.asarray(
            self.engine.fibre_colors.get(name, np.array([1.0, 0.45, 0.85])),
            dtype=float)[:3] * 255.0, 0, 255)
        q = QColorDialog.getColor(
            QColor(int(cur[0]), int(cur[1]), int(cur[2])), self, name)
        if not q.isValid():
            return
        self.engine.fibre_colors[name] = np.array(
            [q.redF(), q.greenF(), q.blueF()], dtype=float)
        row = self.fib_rows.get(name)
        if row is not None:
            row["btn"].setStyleSheet(
                "QPushButton{ border:none; color:%s; font-weight:bold; %s}"
                % (_qcolor(self.engine.fibre_colors[name]), UI_FONT))
        self._refresh_focus()

    @staticmethod
    def _parse_ints(text):
        vals, ignored = [], 0
        for t in re.split(r"[\s,;]+", text or ""):
            ts = t.strip()
            if not ts:
                continue
            if ts.lstrip("-").isdigit() and int(ts) >= 2:
                vals.append(int(ts))
            else:
                ignored += 1
        return vals, ignored

    # ---- the series catalog ----------------------------------------------
    #
    # The list of everything discoverable in engine/series/: the manifest's
    # entries, the .txt files on disk that it never recorded, and any manifest
    # entry whose file has gone. It is a union rather than the manifest alone,
    # because the folder is where a user drops a set of integers to try it and
    # a set nobody wrote down still has to be selectable.
    #
    # Deleting from the list is explicit and only ever touches the one file:
    # the store's own bookkeeping no longer removes files it did not write, so
    # a file that is not loaded can still not be lost by closing the window.

    def _read_catalog(self):
        """Rescan engine/series/ and rebuild the catalog list."""
        from series_store import catalog, SERIES_DIR
        for row in self.catalog_rows.values():
            self._destroy_row(self.catalog_dyn, row["row"])
        self.catalog_rows = {}
        try:
            rows = catalog()
        except Exception as exc:
            self.catalog_status.setText("Could not read the folder: %s" % exc)
            return 0
        loaded = 0
        for r in rows:
            self._add_catalog_row(r)
            if r["name"] in self.engine.series:
                loaded += 1
        try:
            shown = SERIES_DIR
        except Exception:
            shown = "engine/series"
        if rows:
            self.catalog_status.setText(
                "%d set(s) in the folder, %d loaded." % (len(rows), loaded))
        else:
            self.catalog_status.setText(
                "Nothing in %s yet. Drop a .txt of whitespace- or "
                "comma-separated integers in, then press Read folder." % shown)
        return len(rows)

    def _add_catalog_row(self, r):
        # Keyed by filename, not by display name: "a b.txt" and "a-b.txt" both
        # display as "a-b", and two rows sharing a key would silently drop one.
        name = r["name"]
        key = r["file"]
        if key in self.catalog_rows:
            return
        row = QHBoxLayout()
        is_loaded = name in self.engine.series
        if r["missing_file"]:
            badge, tip = "missing", "listed in the manifest, but the file is gone"
        elif is_loaded:
            badge, tip = "loaded", "already in the engine"
        elif r["in_manifest"]:
            badge, tip = "saved", "written by this tool"
        else:
            badge, tip = "on disk", "found in the folder; not in the manifest"
        info = QLabel("%d  %s" % (r["count"], badge))
        info.setToolTip(tip)
        info.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        info.setFixedWidth(96)
        pick = QPushButton("Load")
        pick.setFixedWidth(48)
        pick.setEnabled(not is_loaded and not r["missing_file"])
        pick.clicked.connect(lambda _=False, n=name: self._load_catalog_entry(n))
        rm = QPushButton("\u2715")
        rm.setFixedSize(22, 22)
        rm.setToolTip("Delete %s from the folder" % r["file"])
        rm.clicked.connect(
            lambda _=False, n=name, f=r["file"]: self._delete_catalog_entry(n, f))
        cbox = QCheckBox(name)
        cbox.setEnabled(False)
        cbox.setToolTip("load it to toggle it")
        row.addWidget(cbox, 1)
        row.addWidget(info)
        row.addWidget(pick)
        row.addWidget(rm)
        self.catalog_dyn.addLayout(row)
        self.catalog_rows[key] = {
            "row": row, "cbox": cbox, "info": info, "pick": pick, "rm": rm,
            "name": name}

    def _load_catalog_entry(self, name):
        from series_store import catalog, read_integers
        for r in catalog():
            if r["name"] != name:
                continue
            if r["path"] is None:
                self.catalog_status.setText("%s: the file is missing." % name)
                return False
            vals = read_integers(r["path"])
            if not vals:
                self.catalog_status.setText(
                    "%s: no integers >= 2 in it." % r["file"])
                return False
            try:
                self._add_series(name=name, values=vals)
            except Exception as exc:
                self.catalog_status.setText("%s: %s" % (name, exc))
                return False
            self._read_catalog()
            return True
        return False

    def _delete_catalog_entry(self, name, filename):
        from series_store import SERIES_DIR
        answer = QMessageBox.question(
            self, "Delete set",
            "Delete %s from the folder?\n\nThis removes the file. It cannot be "
            "undone." % filename,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes:
            return False
        path = SERIES_DIR / filename
        try:
            if path.exists():
                path.unlink()
        except Exception as exc:
            self.catalog_status.setText("Could not delete %s: %s" % (filename, exc))
            return False
        # A set that was loaded is still in the engine; the file and the
        # selection are different things and deleting one must not silently
        # change the other.
        self._read_catalog()
        return True

    # ---- the dataset picker ----------------------------------------------
    #
    # The folder is the catalog, exactly as engine/series/ is for integer sets:
    # a CSV dropped in is listed by name and needs no index. "Read folder"
    # rescans and validates, which is also where the space-in-filename
    # convention is applied -- and it reports what it renamed, because a
    # silent rename of a file the user just created is its own small wrongness.
    #
    # Loading runs on a worker thread. The 1M set measures 5.2 s to read and
    # 1.8 s to build the moment cache, which is far too long to hold the event
    # loop for: the window would stop repainting and Qt would decide it had
    # hung. On failure the current carrier is kept -- a half-loaded one would
    # be worse than a refused switch, and the user has to be able to keep
    # working with what they had.

    def _build_userdata_section(self, host):
        """The user-dataset section, above the dataset picker.

        A separate section rather than more rows in the picker: the picker asks
        "which carrier?", this asks "which of my own columns?", and a user file
        in a carrier row would be loaded as a carrier and fail on a missing K.

        The FILE is the store. There is no save here and no dialog to build one
        -- you write the CSV, drop it in engine/userdata/, and tick it. So the
        only controls are Read folder and the checkbox per file, and a refusal
        says what was wrong with the file rather than offering to fix it.
        """
        from dataset_loader import USERDATA_DIR

        title = QLabel("Your datasets  —  n plus your own fields")
        title.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        host.layout().insertWidget(host.layout().count(), title)
        row = QHBoxLayout()
        read = QPushButton("Read folder")
        read.setToolTip(
            "Rescan engine/userdata/ for .csv files. A file needs `n` and at "
            "least one field of your own; it is matched to the carrier by n, "
            "and an n the carrier does not carry is left out rather than "
            "computed. Nothing is loaded by this.")
        read.clicked.connect(self._read_userdata)
        row.addWidget(read)
        row.addStretch(1)
        self._ud_layout = QVBoxLayout()
        host.layout().addLayout(row)
        host.layout().addLayout(self._ud_layout)
        self.ud_rows = {}
        self.ud_status = QLabel("")
        self.ud_status.setWordWrap(True)
        self.ud_status.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        host.layout().addWidget(self.ud_status)
        self.ud_dir = USERDATA_DIR
        self._read_userdata()

    def _read_userdata(self):
        """Rescan engine/userdata/ and rebuild the checkbox rows."""
        from dataset_loader import list_userdata
        for row in self.ud_rows.values():
            self._destroy_row(self._ud_layout, row["row"])
        self.ud_rows = {}
        try:
            found = list_userdata(self.ud_dir)
        except Exception as exc:
            self.ud_status.setText("Could not read the folder: %s" % exc)
            return 0
        applied = set(self.engine.user_dataset_names())
        for info in found:
            self._add_userdata_row(info, info["name"] in applied)
        if not found:
            self.ud_status.setText(
                "No .csv in engine/userdata/. A file is `n` plus one or more "
                "fields of your own; each row is matched to the carrier by n.")
        else:
            self.ud_status.setText(
                "%d file(s), %d applied." % (len(found), len(applied)))
        return len(found)

    def _add_userdata_row(self, info, applied):
        name = info["name"]
        if name in self.ud_rows:
            return
        row = QHBoxLayout()
        fields = ", ".join(info["columns"])
        label = name if info["ok"] else "%s   not usable" % name
        cbox = QCheckBox(label)
        cbox.setToolTip(info["reason"] or (
            "%s\nfields: %s\n\neach row is matched to the carrier by n"
            % (info["path"], fields or "none")))
        cbox.setEnabled(bool(info["ok"]))
        cbox.setChecked(bool(applied) and bool(info["ok"]))
        cbox.toggled.connect(
            lambda on, p=info["path"]: self._toggle_userdata(p, on))
        row.addWidget(cbox, 1)
        self._ud_layout.addLayout(row)
        self.ud_rows[name] = {"row": row, "cbox": cbox, "info": info}

    def _toggle_userdata(self, path, on):
        """Apply or drop a user dataset, and say what the alignment cost.

        The report is the point. A user file that names 50,000 integers and the
        carrier carries 999 leaves 999 values and drops 49,001, and a filter over
        the field would quietly select far fewer rows than the file suggests. So
        the count is stated rather than left to be discovered by a rule returning
        nothing.
        """
        from dataset_loader import load_userdata, UserDataError

        name = Path(path).stem
        try:
            if on:
                res = load_userdata(path, carrier_n=self.engine.n,
                                    reserved=self.engine.reserved_rule_names())
                # The loader reads; the engine aligns, because it holds the
                # carrier and re-derives on every carrier change.
                self.engine.set_user_columns(name, res["n"], res["columns"])
                dropped = len(res["skipped"])
                self.ud_status.setText(
                    "%s: %d field(s), %d value(s) placed%s"
                    % (name, res["n_fields"], len(res["placed"]),
                       "" if not dropped else
                       ", %d n not in the carrier and left out" % dropped))
            else:
                self.engine.remove_user_dataset(name)
                self.ud_status.setText("%s dropped." % name)
        except UserDataError as exc:
            self.ud_rows[name]["cbox"].blockSignals(True)
            self.ud_rows[name]["cbox"].setChecked(False)
            self.ud_rows[name]["cbox"].blockSignals(False)
            self.ud_status.setText(str(exc))
            return
        self._refresh_focus()

    def _read_datasets(self):
        """Rescan the dataset folder, validate each file, apply the name rule."""
        from dataset_loader import list_datasets, sanitize_name, DATASETS_DIR
        for row in self.ds_rows.values():
            self._destroy_row(self.ds_dyn, row["row"])
        self.ds_rows = {}
        try:
            found = list_datasets()
        except Exception as exc:
            self.ds_status.setText("Could not read the folder: %s" % exc)
            return 0
        renamed = []
        for info in found:
            good = sanitize_name(info["name"])
            if good != info["name"]:
                src = info["path"]
                dst = src.with_name(good + ".csv")
                try:
                    src.rename(dst)
                    renamed.append("%s.csv -> %s.csv" % (src.name, dst.name))
                    info = dict(info, name=good, path=dst)
                except Exception as exc:
                    self.ds_status.setText("Could not rename %s: %s"
                                           % (src.name, exc))
            self._add_dataset_row(info)
        ok = [i for i in found if i["ok"]]
        if renamed:
            self.ds_status.setText("Renamed for the space convention: %s"
                                   % "; ".join(renamed))
        elif found:
            self.ds_status.setText(
                "%d file(s) in %s, %d loadable."
                % (len(found), DATASETS_DIR.name, len(ok)))
        else:
            self.ds_status.setText(
                "No .csv in %s yet. Drop one in, then press Read folder."
                % DATASETS_DIR.name)
        return len(found)

    def _add_dataset_row(self, info):
        name = info["name"]
        if name in self.ds_rows:
            return
        row = QHBoxLayout()
        if info["ok"]:
            label = "%s   %s rows   %.0f MB" % (name, info["rows"],
                                                info["size_mb"])
        else:
            label = "%s   not loadable" % name
        cbox = QCheckBox(label)
        cbox.setToolTip(info["error"] or
                        ("missing columns: %s" % ", ".join(info["missing"]))
                        if not info["ok"] else
                        "%s\n%s" % (info["path"], info["path"]))
        cbox.setEnabled(info["ok"])
        load = QPushButton("Load")
        load.setFixedWidth(48)
        load.setEnabled(info["ok"])
        load.clicked.connect(
            lambda _=False, p=info["path"]: self._load_dataset(str(p)))
        row.addWidget(cbox, 1)
        row.addWidget(load)
        self.ds_dyn.addLayout(row)
        self.ds_rows[name] = {"row": row, "cbox": cbox, "load": load,
                              "info": info}

    def _set_ds_current_label(self, path=None):
        try:
            n_rows = int(self.engine.n_rows)
        except Exception:
            n_rows = len(self.engine.n)
        label = "Open: %s" % (path or self.dataset_path or "the default set")
        self.ds_current.setText("%s\n%d rows, n up to %d"
                                % (label, n_rows, self.engine.n_max))

    def _load_dataset(self, path):
        """Swap the carrier, on a worker thread. Returns True on success.

        Everything the filter is made of is carried across: the rule text, the
        mode, the preset, the user datasets, the isocline, the rays and the
        series. A user dataset is re-aligned by lookup rather than trusted --
        a column may name integers the smaller carrier does not carry, and
        those are dropped and reported rather than materialised.
        """
        from dataset_loader import load_dataset
        if getattr(self, "_loading", False):
            self.ds_status.setText("Already loading a dataset.")
            return False
        self._loading = True
        self.ds_status.setText("Loading %s ..." % Path(path).name)
        self._set_busy(True)
        QApplication.processEvents()
        try:
            data = load_dataset(path)
        except Exception as exc:
            self._loading = False
            self._set_busy(False)
            self.ds_status.setText("Could not load %s: %s" % (Path(path).name, exc))
            return False
        from filter_engine import FilterEngine
        engine = FilterEngine(data)
        self.rebind(engine)
        self.dataset_path = path
        self._loading = False
        self._set_busy(False)
        self._read_datasets()
        self._set_ds_current_label(path)
        self.ds_status.setText("Loaded %s." % Path(path).name)
        return True

    def _set_busy(self, on):
        """A visible, non-blocking busy state for a load that takes seconds."""
        if on:
            if getattr(self, "_busy_label", None) is None:
                lab = QLabel("Loading dataset…", self)
                lab.setObjectName("busyOverlay")
                lab.setStyleSheet(
                    "QLabel{ background:%s; color:%s; border:1px solid %s;"
                    " padding:10px 16px; %s}"
                    % (UI_FIELD_BG, UI_TEXT, UI_BORDER_INPUT, UI_FONT))
                lab.setAlignment(Qt.AlignCenter)
                self._busy_label = lab
            self._busy_label.resize(220, 40)
            parent = self.canvas.native
            self._busy_label.setParent(parent)
            self._busy_label.move(max(0, parent.width() // 2 - 110),
                                  max(0, parent.height() // 2 - 20))
            self._busy_label.raise_()
            self._busy_label.show()
        elif getattr(self, "_busy_label", None) is not None:
            self._busy_label.hide()

    def _add_series_row(self, name):
        if name in self.series_rows:
            return
        color = self.engine.series_colors.get(name, np.array([0.2, 1.0, 0.45]))
        row = QHBoxLayout()
        btn = QPushButton("\u25a0")
        btn.setFixedSize(26, 22)
        btn.setStyleSheet(
            "QPushButton{ border:none; color:%s; font-weight:bold; %s}"
            % (_qcolor(color), UI_FONT)
        )
        btn.clicked.connect(lambda _=False, n=name: self._pick_series_color(n))
        cbox = QCheckBox(name)
        cbox.setChecked(self.engine.series_visible.get(name, True))
        cbox.toggled.connect(lambda on, n=name: self._toggle_series(n, on))
        count = QLabel("%d" % int(self.engine.series[name].size))
        count.setFixedWidth(48)
        count.setStyleSheet("color:%s; %s" % (UI_TEXT_DIM, UI_FONT))
        rm = QPushButton("\u2715")
        rm.setFixedSize(22, 22)
        rm.clicked.connect(lambda _=False, n=name: self._remove_series(n))
        row.addWidget(btn)
        row.addWidget(cbox, 1)
        row.addWidget(count)
        row.addWidget(rm)
        self.series_dyn.addLayout(row)
        self.series_rows[name] = {"row": row, "btn": btn, "cbox": cbox,
                                  "count": count, "rm": rm}

    def _add_series(self, name=None, values=None, label=None):
        name = str(name or self.ds_name.text() or "").strip()
        if not name:
            self.ds_status.setText("Enter a series name first.")
            return False
        if values is None:
            values, ignored = self._parse_ints(self.ds_text.toPlainText())
        else:
            ignored = 0
        if not values:
            self.ds_status.setText(
                "No integers parsed (%d ignored)." % ignored
            )
            return False
        try:
            total, appended = self.engine.add_dataset(name, values)
        except Exception as exc:
            self.ds_status.setText("Add failed: %s" % exc)
            return False
        self.ds_text.clear()
        self.ds_name.clear()
        self._add_series_row(name)
        self._refresh_bounds()
        self.ds_status.setText(
            "%s: %d member(s), %d value(s) metricized %s. Toggleable layer; "
            "filter with in_series('%s')." % (name, total, appended,
                                             "(new rows)" if appended else "(in base)", name)
        )
        self._save_series(silent=True)
        return True

    def _add_dataset_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select dataset (integer list or CSV)", "",
            "Text/CSV (*.txt *.csv);;All files (*)"
        )
        if not path:
            return
        txt = Path(path).read_text(encoding="utf-8", errors="ignore")
        vals, _ = self._parse_ints(txt)
        if not vals:
            self.ds_status.setText("No integers found in %s" % path)
            return
        self._add_series(name=Path(path).stem, values=vals)

    def _toggle_series(self, name, on):
        self.engine.series_visible[name] = bool(on)
        self._refresh_focus()

    def _pick_series_color(self, name):
        cur = np.asarray(self.engine.series_colors.get(name, [0.2, 1.0, 0.45]), dtype=float)
        rgb = np.clip(cur[:3] * 255.0, 0, 255)
        alpha = int(cur[3] * 255) if cur.size > 3 else 255
        q = QColorDialog.getColor(
            QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), alpha), self, name
        )
        if not q.isValid():
            return
        self.engine.series_colors[name] = np.array(
            [q.red() / 255.0, q.green() / 255.0, q.blue() / 255.0, q.alpha() / 255.0]
        )
        self.series_rows[name]["btn"].setStyleSheet(
            "QPushButton{ border:none; color:%s; font-weight:bold; %s}"
            % (_qcolor(self.engine.series_colors[name]), UI_FONT)
        )
        self._refresh_focus()
        self._save_series(silent=True)

    def _remove_series(self, name):
        self.engine.remove_dataset(name)
        row = self.series_rows.pop(name, None)
        if row is not None:
            self._destroy_row(self.series_dyn, row["row"])
        self._refresh_focus()
        self._save_series(silent=True)

    def rebind(self, engine):
        """Adopt a different carrier, carrying the whole filter across.

        Everything the user has set is kept -- the rule text, the mode, the
        preset, the point size, which user datasets are applied, the isocline, the
        rays and the series -- because a
        dataset switch is a comparison, and a comparison where the filter reset
        itself is not one.

        Two things cannot be carried verbatim and are not:

        * The level pickers. A level ticked on the 1M set may not exist on a
          smaller one, and a smaller set has levels the larger one never had.
          The tick state is carried and intersected with the new range, then
          padded with the new levels, so "I am looking at Omega 1-3" survives
          and "I was looking at Omega 18, which does not exist here" becomes a
          consistent request rather than a dangling one.
        * The isocline's integer, if it is not in the new carrier. The box is
          cleared rather than left holding an n that selects nothing, because a
          spin box showing a number that matches nothing reads as a broken tool.
        """
        old = self.engine
        # Everything the user has set, read off the old engine before it goes.
        # The fibre sets and series need their *definitions* carried, not just
        # their visibility: a new FilterEngine has neither, and carrying the tick
        # state alone left "six" silently gone after a switch.
        fib_defs = {name: (rec["text"], rec["mode"],
                            old.fibre_colors.get(name),
                            old.fibre_visible.get(name, True))
                    for name, rec in old.fibres.items()}
        ser_defs = {name: (np.asarray(vals, dtype=np.int64),
                           old.series_colors.get(name),
                           old.series_visible.get(name, True))
                    for name, vals in old.series.items()}
        # The user datasets' sparse key and values, not their derived columns.
        # Carrying the columns would carry the OLD carrier's length; the new
        # engine re-derives them from this against its own n, which is the one
        # thing a switch can do to them.
        ud_defs = {name: (n_vals, fields)
                   for name, (n_vals, fields) in old.user_data.items()}
        fib_n = getattr(old, "fiber_n", None)
        rule_text = old.rule_text
        highlight = old.highlight_mode
        preset = old.preset_idx
        color_count = old.color_count

        self.engine = engine
        self.canvas.rebind(engine)

        # series first, and through carry_series rather than add_dataset: a
        # series is carried as a *selection*, and add_dataset would re-append
        # every member that lies beyond the new carrier's range.  Going from the
        # 100k set to the 1k set that left 20666 rows instead of 999, so the
        # prior dataset was still in the coordinate system.
        for name, (vals, colour, on) in ser_defs.items():
            try:
                engine.carry_series(name, vals, color=colour, visible=on)
            except Exception as exc:
                print("rebind: series %r not carried: %s" % (name, exc))
                continue
        for name, (text, mode, colour, on) in fib_defs.items():
            try:
                engine.set_fibre(name, text, mode=mode, color=colour)
            except ValueError as exc:
                print("rebind: fibre set %r not carried: %s" % (name, exc))
                continue
            engine.fibre_visible[name] = on
        # a fibre set's membership is a property of the carrier, so it is
        # recomputed from the carried text against the new one
        engine.rebind_fibres()
        # Same for a user dataset, and the count of what the new carrier does
        # not carry is reported rather than left to be discovered by a rule
        # matching nothing.
        ud_carried, ud_dropped = [], []
        for name, (n_vals, fields) in ud_defs.items():
            try:
                engine.set_user_columns(name, n_vals, fields)
            except ValueError as exc:
                print("rebind: user dataset %r not carried: %s" % (name, exc))
                continue
            carrier = {int(v) for v in engine.n}
            ud_carried.append(name)
            ud_dropped.append(sum(1 for v in n_vals if int(v) not in carrier))
        if ud_carried:
            self.ud_status.setText(
                "%s carried onto the new carrier%s"
                % (", ".join(ud_carried),
                   "" if not any(ud_dropped) else
                   "; %d value(s) the new carrier lacks were dropped"
                   % sum(ud_dropped)))
        engine.set_highlight_mode(highlight)
        engine.set_preset(preset)
        engine.set_color_count(color_count)
        engine.set_rule_text(rule_text)

        # the isocline only survives if its n is in the new carrier
        if fib_n is None or not engine.set_fiber(fib_n):
            engine.clear_fiber()
            self.fiber_spin.setValue(0)
            self.fiber_label.setText(
                "Pick an integer N to highlight all n sharing its exact "
                "rational K(n).")
        else:
            self.fiber_spin.setValue(int(fib_n))
            self.fiber_label.setText(
                "K-fiber of N=%d: %d member(s) -> %s"
                % (engine.fiber_n, engine.fiber_size,
                   ", ".join(str(x) for x in engine.fiber_members[:30])))

        self._refresh_bounds()
        for name in list(self.engine.fibres):
            self._add_fibre_row(name)
        self._refresh_fibre_rows()
        # The rule text is owned by the field, not the engine: every refresh
        # reads the field and writes it into the engine. Carrying it onto the
        # engine alone therefore loses it at the first refresh after the switch,
        # which is exactly what happened.
        if self.rule_edit.text() != rule_text:
            self.rule_edit.setText(rule_text)
        for name in list(self.engine.series):
            self._add_series_row(name)
        self._read_catalog()
        self._read_datasets()
        self.mode_showhide.setChecked(not self.engine.highlight_mode)
        self.mode_highlight.setChecked(self.engine.highlight_mode)
        # Signals blocked: the engine value was just set from the carried state,
        # so letting the toggle fire would repaint a second time for nothing.
        # Set before _refresh_focus, which paints once with the right ramp.
        self.color_count_cb.blockSignals(True)
        self.color_count_cb.setChecked(self.engine.color_count == "omega")
        self.color_count_cb.blockSignals(False)
        for i, btn in enumerate(self.mode_buttons):
            btn.setChecked(i == self.engine.preset_idx)
        self._refresh_focus()
        self._sync_preset_controls()

    def _refresh_bounds(self):
        """After the carrier grows: rebuild the layer-level pickers."""
        hi = self.engine.n_max
        # The minimum stays 0: 0 is the "none" special value, and dropping it
        # here would silently turn a cleared fibre box back into a preselected
        # n_min every time the carrier grows.
        self.fiber_spin.setRange(0, min(hi, 2_147_483_647))
        for name in list(self.engine.series):
            self._add_series_row(name)
            rows = self.series_rows.get(name)
            if rows:
                rows["count"].setText("%d" % int(self.engine.series[name].size))
        self._update_base_label()
        self._refresh_focus()

    def _update_base_label(self):
        self.base_label.setText(
            "Base: n = %d .. %d  (%d rows)  \u00b7  series layered over it."
            % (self.engine.n_min, self.engine.n_max, len(self.engine.n))
        )

    def _save_series(self, silent=False):
        try:
            from fibre_store import save_fibres
            from series_store import save

            n = save(self.engine)
            # Fibre sets ride along with the series save: both are "things I built in
            # this session", and making the user remember which button persists
            # which is a way to lose work.
            r = save_fibres(self.engine)
            if not silent:
                self.ds_status.setText(
                    "Saved %d series to engine/series/ and %d fibre set(s) to "
                    "engine/fibres/." % (n, r))
        except Exception as exc:
            if not silent:
                self.ds_status.setText("Save failed: %s" % exc)

    def _load_series(self):
        try:
            from fibre_store import load_fibres
            from series_store import load

            before = set(self.engine.series)
            n = load(self.engine)
            r, rfail = load_fibres(self.engine)
            for name in self.engine.fibres:
                self._add_fibre_row(name)
            for name in self.engine.series:
                self._add_series_row(name)
            if n or set(self.engine.series) != before:
                self._refresh_bounds()
            self.ds_status.setText(
                "Loaded %d saved series and %d fibre set(s)."
                % (n, r) if (n or r) else "No saved series or fibre sets found."
            )
        except Exception as exc:
            self.ds_status.setText("Reload failed: %s" % exc)

    def _on_color_count(self, on):
        """Repaint with the other prime-factor count.

        Deliberately not routed through _refresh_focus. The engine's rule epoch
        is untouched by a colour change, so the focus is already correct; going
        through the filter path would recompute every cached mask and republish
        a query that reads identically, and a control that appears to filter
        when it does not is the sort of thing that makes a UI untrustworthy.
        The camera is left alone too, since nothing about the view changed.
        """
        self.engine.set_color_count("omega" if on else "Omega")
        self.canvas.repaint_colors(self.rule_edit.text())

    def _apply_preset(self, idx):
        """Switch to a view preset, ignoring out-of-range indices."""
        n_modes = self.engine.preset_count()
        if not 0 <= idx < n_modes:
            return
        if idx == self.engine.preset_idx:
            return
        self.engine.set_preset(idx)
        self._sync_preset_controls()
        self._refresh_focus()
        self.canvas.reset_view()

    def _on_mode_choice(self, *_):
        for i, btn in enumerate(self.mode_buttons):
            if btn.isChecked():
                self._apply_preset(i)
                return

    def _on_axis_pick(self, idx, combo):
        """Override one axis of the active preset from its combo box.

        A preset switch wiped the overrides, so picking resets nothing about
        the mode; it only re-fits the camera to the new axis, the same way
        _apply_preset does after an axis change.
        """
        key = combo.currentData()
        try:
            self.engine.set_axis_override(idx, key)
        except ValueError:
            return
        self._refresh_focus()
        self.canvas.reset_view()

    def _sync_preset_controls(self):
        """Sync controls that depend on the active view preset.

        There is no size scale to keep in step: both modes are logarithmic in
        x by construction, so a mode switch is the only thing that can move
        the axes and this is it. The axis pickers follow the preset's axis
        keys -- overrides are wiped by set_preset, so after a mode switch they
        always read the preset's own columns.
        """
        i = self.engine.preset_idx
        if 0 <= i < len(self.mode_buttons):
            btn = self.mode_buttons[i]
            if not btn.isChecked():
                btn.setChecked(True)
        keys = self.engine.axis_keys()
        for idx, combo in enumerate(self.axis_pickers):
            want = keys[idx]
            combo.blockSignals(True)
            for r in range(combo.count()):
                if combo.itemData(r) == want:
                    combo.setCurrentIndex(r)
                    break
            combo.blockSignals(False)

    def _sync_size_widgets(self):
        """Push self.size_index into the bar's label and end-of-scale buttons."""
        px, name = POINT_SIZE_STEPS[self.size_index]
        self.size_value.setText(name)
        # Name only in the label; the pixels live in the tooltip so the scale
        # still reports exactly what the renderer is using.
        self.size_value.setToolTip("%.0f px" % px)
        self.size_minus.setEnabled(self.size_index > 0)
        self.size_plus.setEnabled(self.size_index < len(POINT_SIZE_STEPS) - 1)

    def _set_size_index(self, index, refresh=True):
        """Clamp onto the 5-step point-size scale and apply it.

        Single entry point for the bar buttons, the -/+ keys and any future
        caller, so the label, the end-of-scale button states and the renderer
        cannot drift apart. Clamps rather than wraps: the scale is visibly
        bounded, and the end buttons grey out to say so.
        """
        self.size_index = max(0, min(int(index), len(POINT_SIZE_STEPS) - 1))
        self._sync_size_widgets()
        if refresh:
            self.canvas.refresh(
                self.rule_edit.text(),
                point_size=POINT_SIZE_STEPS[self.size_index][0],
            )

    def _on_size_step(self, delta):
        self._set_size_index(self.size_index + delta)

    def _schedule_rule(self, *_):
        self._rule_timer.start()

    def _split_preview(self, text):
        """split_rule_text over a candidate, without disturbing the engine.

        filter_engine.split_rule_text reads self.rule_text, and setting that to a
        rejected rule would replace the last good rule along with the last good
        focus. The window has to try a rule before it accepts one, so the question
        is asked of a string here rather than of engine state.
        """
        saved = self.engine.rule_text
        self.engine.set_rule_text(text)
        try:
            return self.engine.split_rule_text()
        finally:
            self.engine.set_rule_text(saved)

    def _rule_evaluates(self, filter_text):
        """True when the filter half of a candidate rule is a real mask."""
        return self.engine.evaluate_rule(filter_text) is not None

    def _apply_rule(self):
        self._rule_timer.stop()
        text = self.rule_edit.text()
        if not text.strip():
            self.canvas.refresh("")
            self._set_focus_status()
            return
        # The splitter's complaint first, and separately from the evaluator's.
        # They are different faults and only one is a typo: `A or highlight(B)`
        # parses and evaluates perfectly, so without this the rule would be
        # accepted and drawn as a single mask where two searches were asked for.
        _filt, _hl, split_err = self._split_preview(text)
        if split_err or (_filt and not self._rule_evaluates(_filt)):
            self._set_rule_status(split_err or "invalid rule", False)
            return
        # refresh() sets the engine's rule text, and only refresh() does. The
        # early return above deliberately leaves the previous text in place, so
        # that the last good focus survives -- which means the engine still holds
        # the last good RULE too. Every other reader of focus_mask() (the status
        # line, an export, a later repaint) therefore sees the accepted rule and
        # not the rejected one. Setting it here instead would leave a rejected
        # rule on the engine, and the next focus_mask() would return None: the
        # view then blanks one repaint after a typo rather than holding steady.
        self.canvas.refresh(text)
        self._set_focus_status()

    def on_window_close(self):
        self._save_series(silent=True)


def _qcolor(spec):
    c = np.clip(np.asarray(spec, dtype=float) * 255.0, 0, 255)
    if c.size > 3:
        return "rgba(%d,%d,%d,%d)" % (int(c[0]), int(c[1]), int(c[2]), int(c[3]))
    return "rgb(%d,%d,%d)" % (int(c[0]), int(c[1]), int(c[2]))