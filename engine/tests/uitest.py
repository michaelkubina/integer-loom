"""Offscreen Qt chrome checks: the harness, and the themed suites it runs.

This used to be one 1,285-line _ui_checks inside main.py, holding the action
bar, the keyboard table, the mouse schema, free fly, the popovers, the rule
field, the inspector, the point-size stepper and the style pass in a single
function body. The assertions are unchanged; they are now in one module per
subject, and this file owns only what they share:

* building the window, offscreen;
* Ctx, which carries the window, the app and the check callback;
* the event-synthesis helpers, so a check can press a real key or synthesise a
  real vispy mouse event rather than calling the handler directly.

Two widgets are read by nearly every suite, so they live on Ctx rather than
being rediscovered in whichever module happens to run first: win.bar and the
grid cell the bar and the canvas share.

The suites run in the order listed in SUITES, which is the order the checks used
to run in: a check that depends on a widget an earlier check opened still sees
the state it expects.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

# Run order. This is the order the checks ran in when they were one function,
# and it still matters: a suite that opens a popover, or leaves a preset
# changed, is seen by the suites after it.
SUITES = None  # filled in at the bottom, after the modules exist


class Ctx:
    """What every themed suite is handed.

    `bar` and `cell` are properties rather than values so they are resolved
    lazily, once the window exists, and so a suite can read them without
    depending on run order.
    """

    def __init__(self, win, app):
        self.win = win
        self.app = app
        self.fails = 0

    @property
    def bar(self):
        return self.win.bar

    @property
    def cell(self):
        return self.win.canvas.native.parentWidget()

    def chk(self, name, cond, detail=""):
        ok = bool(cond)
        print("  %-38s %s %s" % (name, "PASS" if ok else "FAIL", detail))
        if not ok:
            self.fails += 1


def run(engine):
    """Build the window offscreen and run every themed suite.

    The window is never exercised by --selftest, so every piece of Qt layout
    logic (the action bar overlay, the point-size stepper, the cube's new home)
    would otherwise be untested. Runs against a real VolumeCanvas because the
    bar is a sibling of `canvas.native`; if no GL context is available this
    reports that rather than silently passing.
    """
    # Must be set before QApplication picks its platform plugin.
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("PYOPENGL_PLATFORM", "egl")

    from PySide6.QtWidgets import QApplication
    import atexit

    from app.data import session_store
    from app.ui.window import VolumeWindow, apply_ui_font
    from app.ui.canvas import VolumeCanvas

    app = QApplication.instance() or QApplication([])
    apply_ui_font(app)

    # The suite gets its own session file, and the path is bound *at
    # registration* -- not looked up when the handler runs. A window that saves
    # its session on every focus change would otherwise overwrite the user's with
    # whatever the suite happened to have typed, and the next launch would open a
    # query they never wrote. Binding the value matters: an atexit handler that
    # re-reads the module attribute runs after any other handler that restores it,
    # and then cleans up the wrong directory. That is not hypothetical; it
    # happened here and deleted engine/ outright.
    _sandbox = Path(tempfile.mkdtemp(prefix="uitest-session-"))
    session_store.SESSION_PATH = _sandbox / "session.json"
    atexit.register(shutil.rmtree, str(_sandbox), True)

    try:
        win = VolumeWindow(engine, VolumeCanvas(engine))
    except Exception as exc:  # pragma: no cover - environment dependent
        print("uitest FAILED: could not build the window (%s: %s)"
              % (type(exc).__name__, exc))
        print("a GL context is required; try PYOPENGL_PLATFORM=osmesa")
        return 1

    win.resize(1560, 900)
    win.show()
    app.processEvents()

    ctx = Ctx(win, app)

    # A check that raises is a failure, not a crash: report it and stop cleanly
    # so the harness never exits on a bare traceback.
    try:
        for module in SUITES:
            module.run(ctx)
    except Exception as exc:
        print("  %-38s FAIL %s: %s"
              % ("ui check sequence", type(exc).__name__, exc))
        print("uitest FAILED (exception)")
        return 1

    win.close()
    print("uitest %s" % ("OK" if ctx.fails == 0 else "FAILED (%d)" % ctx.fails))
    return 1 if ctx.fails else 0


def _synthetic_mouse(kind, at):
    """A left-button mouse event at a global position, for the event filter."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    return QMouseEvent(kind, QPointF(at[0], at[1]), QPointF(at[0], at[1]),
                       Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)


def _click_outside(win):
    """Push a click well clear of any popover through the window's filter."""
    from PySide6.QtCore import QEvent
    win.eventFilter(None, _synthetic_mouse(
        QEvent.MouseButtonPress, (win.width() - 3, win.height() - 3)))
    return True


def _qt_key(name):
    """The vispy key a real Qt key press produces for `name`.

    Mirrors vispy's Qt backend `_keyEvent`: a key in its KEYMAP is translated
    by name, and anything else in the printable range becomes
    `chr(<Qt key code>)` — which for a letter is the **upper case** character,
    because vispy's KEYMAP holds modifiers, arrows, navigation and function
    keys but no letters at all.

    This is not a detail. The FlyCamera's own keymap is written in upper case
    ('W', 'A', 'S', 'D'), so WASD flies in Free-Fly; a pan table written in
    lower case never sees the key Qt actually sends, so WASD did not pan in
    Regular mode. A check that built `keys.Key('a')` by hand was testing a key
    the platform never delivers, and passing.
    """
    from PySide6.QtCore import Qt
    from vispy.util import keys as vispy_keys
    named = {"Left": vispy_keys.LEFT, "Right": vispy_keys.RIGHT,
             "Up": vispy_keys.UP, "Down": vispy_keys.DOWN,
             "Escape": vispy_keys.ESCAPE, "F11": vispy_keys.F11}
    if name in named:
        return named[name]
    code = {"a": Qt.Key_A, "d": Qt.Key_D, "w": Qt.Key_W, "s": Qt.Key_S}.get(name)
    if code is not None:
        return vispy_keys.Key(chr(int(code)))
    return vispy_keys.Key(name)


def _press_key(win, name):
    """Deliver a keypress the way the canvas does, by vispy's key name.

    Emitted on `canvas.events.key_press` rather than handed to `_on_key`, so
    every *other* handler of that event runs too. That is the point for the
    mode keys: vispy's own key binding is the one that would take F11 and
    Escape, and it does not consult `handled`, so a test that skipped it could
    not tell the two apart.
    """
    from vispy.app.canvas import KeyEvent
    win.canvas.events.key_press(KeyEvent(type="key_press", key=_qt_key(name)))
    return True


def _press_escape(win):
    """Deliver an Escape keypress the way the canvas does."""
    return _press_key(win, "Escape")


def _pan_delta(win, name):
    """Camera-centre movement caused by one pan key, as a 3-vector.

    Delivered as a real event with the key the *platform* would send (`_qt_key`),
    not with a hand-made name: reading `camera.center` directly rather than
    projecting a point to screen space, because the offscreen GL path cannot
    resolve a projection here and a projected probe silently reports zero for
    some axes. The centre is exact.
    """
    import numpy as np
    before = np.asarray(win.canvas.camera.center, dtype=np.float64)
    _press_key(win, name)
    return np.asarray(win.canvas.camera.center, dtype=np.float64) - before


def _mouse(win, kind, pos, button=None, buttons=(), modifiers=(), delta=(0.0, 0.0)):
    """Push one vispy mouse event through the canvas, as the Qt backend would.

    Emitted on the canvas rather than handed to a handler directly, so the
    checks below go through the same wiring, ordering and event objects the
    real pointer does, not just through the arithmetic.
    """
    return getattr(win.canvas.events, kind)(
        pos=pos, button=button, buttons=list(buttons),
        modifiers=tuple(modifiers), delta=delta)


def _drag(win, button, dpos, modifiers=(), at=(700.0, 400.0), steps=4):
    """A whole press / move... / release drag of `button` by `dpos` pixels.

    `steps` move events, not one, so an implementation that accumulates
    per-move deltas is distinguishable from one anchored at the press.
    """
    _mouse(win, "mouse_press", at, button, [button], modifiers)
    for i in range(1, steps + 1):
        frac = i / float(steps)
        _mouse(win, "mouse_move",
               (at[0] + dpos[0] * frac, at[1] + dpos[1] * frac),
               button, [button], modifiers)
    _mouse(win, "mouse_release", (at[0] + dpos[0], at[1] + dpos[1]),
           button, [], modifiers)


def _cam_state(cam):
    """Everything a mouse gesture can move, as one plain comparable tuple.

    `(azimuth, elevation, scale_factor, center)`, all Python floats: a tuple of
    them compares with `==` and reports a difference exactly, which is what the
    schema checks need when they assert that a gesture left a property *alone*
    untouched. A numpy array in the middle would raise instead.
    """
    cx, cy, cz = cam.center
    return (float(cam.azimuth), float(cam.elevation), float(cam.scale_factor),
            (float(cx), float(cy), float(cz)))


def _has_popover_ancestor(widget):
    """True if `widget` sits somewhere inside a Popover, scroll wrap and all."""
    node = widget
    while node is not None:
        if node.objectName() == "popover":
            return True
        node = node.parentWidget()
    return False


# Imported at the bottom so each themed module can import uitest back for the
# event helpers without a circular import at module-definition time.
import uitest_bar          # noqa: E402
import uitest_carrier      # noqa: E402
import uitest_fly          # noqa: E402
import uitest_inspector    # noqa: E402
import uitest_keys         # noqa: E402
import uitest_mouse        # noqa: E402
import uitest_pick          # noqa: E402
import uitest_popover      # noqa: E402
import uitest_rule_help        # noqa: E402
import uitest_rulefield    # noqa: E402
import uitest_session       # noqa: E402
import uitest_settings       # noqa: E402
import uitest_shot          # noqa: E402
import uitest_sizer        # noqa: E402
import uitest_style        # noqa: E402
import uitest_twosearch    # noqa: E402

SUITES = (
    uitest_bar,
    uitest_keys,
    uitest_mouse,
    uitest_fly,
    uitest_session,
    uitest_sizer,
    uitest_pick,
    uitest_popover,
    uitest_rule_help,
    uitest_rulefield,
    uitest_shot,
    uitest_inspector,
    uitest_style,
    uitest_twosearch,
    uitest_carrier,
    uitest_settings,
)
