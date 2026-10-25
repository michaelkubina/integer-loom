"""UI checks: free fly: the look, the keys, the hint, and that the orbit schema is inert.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    import numpy as np
    win, app, chk = ctx.win, ctx.app, ctx.chk
    cell = ctx.cell
    from uitest import _press_key
    from PySide6.QtCore import Qt
    FLY_AT = (700.0, 400.0)   # where the free-fly look is measured from

    # --- free fly: the look, the keys, the hint ----------------------------
    # The up axis, first, because everything else about free-fly is relative to
    # it and the two modes used to disagree: the turntable renders with vispy's
    # default up='+z' (the Omega layer axis, what a user sees stacked upwards)
    # while the fly camera declared up='+y' (K), so entering free-fly rolled the
    # volume by ~81 degrees from the view the user had just chosen. Asserted as
    # *the same axis* rather than a hard-coded vector, so a deliberate change to
    # FLY_UP has to be made in both cameras or not at all.
    from app.ui.camera import FLY_UP, FLY_UP_AXIS
    tt_up = np.asarray(win.canvas.turntable._get_dim_vectors()[0], dtype=float)
    win.mode_toggle.setChecked(True)
    app.processEvents()
    fly_up = np.asarray(win.canvas.fly_camera._get_directions()[3], dtype=float)
    chk("free-fly's up axis is the one Regular mode renders up",
        win.canvas.fly_camera.up == "+%s" % FLY_UP_AXIS
        and float(np.abs(FLY_UP @ fly_up)) > 0.9
        and float(np.abs(tt_up @ FLY_UP)) > 0.9,
        "turntable up=%s, fly up=%s, FLY_UP=%s"
        % (win.canvas.turntable.up, win.canvas.fly_camera.up,
           np.round(FLY_UP, 2).tolist()))

    # The look is a part of the engine, and the look is the part that was
    # broken, so it is measured the way a person would notice it: in degrees of
    # view turn per pixel of mouse travel, with the mouse held still. A camera
    # that "jumps when clicked" is one where a zero-pixel move turns the view,
    # and that was 118 degrees here.
    from vispy.app.canvas import MouseEvent
    from vispy.scene.canvas import SceneMouseEvent

    def mk(kind, pos, button, buttons, press):
        """One fly-camera mouse event, delivered the way the canvas does."""
        return SceneMouseEvent(
            event=MouseEvent(type=kind, pos=pos, button=button, buttons=buttons,
                             modifiers=(), delta=(0.0, 0.0),
                             press_event=press),
            visual=win.canvas.view)

    def _fly_turn(fn):
        """Run `fn` against the fly camera and return how far the view turned.

        A handler that raises returns NaN rather than propagating, so a look
        that has been broken in a way that throws fails these checks by name
        instead of aborting the rest of the suite on the first one.
        """
        cam = win.canvas.fly_camera

        def fwd():
            return np.asarray(cam._move_basis()[0], dtype=float)

        try:
            press = mk("mouse_press", FLY_AT, 1, [1], None)
            cam.viewbox_mouse_event(press)
            before_fwd = fwd()
            after_fwd = fn(mk, press, cam)
        except Exception as exc:  # noqa: BLE001 - reported as a failed check
            print("      (fly look raised %s: %s)" % (type(exc).__name__, exc))
            return float("nan")
        return float(np.degrees(np.arccos(
            np.clip(float(after_fwd @ before_fwd), -1.0, 1.0))))

    win.mode_toggle.setChecked(True)
    app.processEvents()
    rate = win.canvas.fly_camera.LOOK_DEG_PER_PX

    def _hold_still(mk, press, cam):
        cam.viewbox_mouse_event(mk("mouse_move", FLY_AT, 1, [1], press.mouse_event))
        return np.asarray(cam._move_basis()[0], dtype=float)

    still = _fly_turn(_hold_still)

    def _drag_n(mk, press, cam, n=40, steps=1):
        for i in range(1, steps + 1):
            y = FLY_AT[1] + (n / steps) * i
            ev = mk("mouse_move", (FLY_AT[0], y), 1, [1], press.mouse_event)
            cam.viewbox_mouse_event(ev)
        return np.asarray(cam._move_basis()[0], dtype=float)

    one = _fly_turn(lambda mk, press, cam: _drag_n(mk, press, cam, 40, 1))
    four = _fly_turn(lambda mk, press, cam: _drag_n(mk, press, cam, 40, 4))
    eight = _fly_turn(lambda mk, press, cam: _drag_n(mk, press, cam, 40, 8))
    chk("holding the left button still turns the view not at all",
        still < 1e-9, "a 0-pixel move turned the view %.4f deg" % still)
    chk("the fly look turns the view by the declared rate per pixel",
        abs(one - rate * 40) < 1e-6,
        "40px pitched the view %.4f deg, want %.4f (%s deg/px)"
        % (one, rate * 40, rate))
    chk("the fly look does not depend on how many moves arrived",
        abs(four - one) < 1e-6 and abs(eight - one) < 1e-6,
        "as 1/4/8 move events: %.4f / %.4f / %.4f deg" % (one, four, eight))

    # Which way it turns, in the screen frame rather than in the parameterisation.
    # A total angle of N degrees is the same number whether the drag turns the
    # view left or right, so it cannot see an inverted look at all -- and the
    # inversion was real: the yaw sign had been cancelling the handedness of a
    # +y-vertical spherical parameterisation, and moving the horizon to +z
    # silently flipped it. Resolving the forward's movement along the camera's
    # own screen-right and screen-up is frame-invariant, so this is the check
    # that says "drag right, look right" rather than "turned 20 degrees".
    def _look_dir(dpos):
        cam = win.canvas.fly_camera
        press = mk("mouse_press", FLY_AT, 1, [1], None)
        cam.viewbox_mouse_event(press)
        f0, r0, u0 = [np.asarray(v, dtype=float) for v in cam._move_basis()]
        cam.viewbox_mouse_event(mk("mouse_move",
                                   (FLY_AT[0] + dpos[0], FLY_AT[1] + dpos[1]),
                                   1, [1], press.mouse_event))
        f1 = np.asarray(cam._move_basis()[0], dtype=float)
        delta = f1 - f0
        return float(delta @ r0), float(delta @ u0)

    right_r, right_u = _look_dir((40.0, 0.0))
    up_r, up_u = _look_dir((0.0, -40.0))
    chk("the look turns the way the drag reads, in the screen frame",
        right_r > 0.01 and abs(right_u) < right_r and up_u > 0.01
        and abs(up_r) < up_u,
        "drag right 40px -> forward moved %+.4f toward screen-right (%+.4f up)"
        " | drag up 40px -> %+.4f toward screen-up (%+.4f right)"
        % (right_r, right_u, up_u, up_r))

    # Pitch must stop at the limit instead of crossing the pole, where the
    # look's basis is undefined and used to bounce between -89 and -81 degrees
    # forever. The assertion is that the view ends up *parked on* the limit
    # after unbounded travel, not merely inside some bound: a drag of 1000
    # degrees would wrap right around and could leave the elevation anywhere,
    # so "within the limit" would pass a look that is not clamped at all.
    # Measured along FLY_UP, which is the axis the pitch is actually about.
    limit = win.canvas.fly_camera.MAX_ELEVATION_DEG
    _fly_turn(lambda mk, press, cam: _drag_n(mk, press, cam, 2000, 40))
    elev = float(np.degrees(np.arcsin(np.clip(
        float(np.asarray(win.canvas.fly_camera._move_basis()[0],
                         dtype=float) @ FLY_UP), -1.0, 1.0))))
    chk("the fly look parks on the pitch limit instead of crossing the pole",
        abs(abs(elev) - limit) < 1e-6,
        "elevation after 1000 deg of pitch travel: %.4f deg (limit %.0f)"
        % (elev, limit))

    # Aiming the view from outside a drag (a view-snap button) must not be
    # undone by the next mouse move, which re-anchors its angles on press.
    cam = win.canvas.fly_camera
    win.canvas.aim_fly(0.0, 0.0)
    aimed = np.asarray(cam._move_basis()[0], dtype=float)
    _fly_turn(lambda mk, press, cam: _drag_n(mk, press, cam, 0, 1))
    kept = np.asarray(cam._move_basis()[0], dtype=float)
    chk("the fly look re-anchors on the view it finds, not a stale one",
        np.allclose(aimed, kept, atol=1e-6),
        "aimed %s, after a 0px drag %s" % (np.round(aimed, 4),
                                           np.round(kept, 4)))

    # Flight slows as the eye dives. _scale_factor is a constant set once from
    # the scene extent, so without this the same key press moves the camera the
    # same distance outside the cloud and inside it, and a press deep in the
    # plot throws the view past what it was about to look at. Driven through
    # the real timer step and compared as distance actually travelled, which is
    # the failure mode a user feels -- not the multiplier in isolation.
    from app.ui.camera import SCENE_CENTRE
    from types import SimpleNamespace
    entry_eye = np.asarray(win.canvas._fly_entry[1], dtype=float)

    def _travelled(eye):
        cam.center = tuple(eye)
        cam._speed = np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        cam._acc = np.zeros(6)
        cam._brake = np.zeros(6)
        before = np.asarray(cam.center, dtype=float)
        cam.on_timer(SimpleNamespace(dt=0.016))
        return float(np.linalg.norm(np.asarray(cam.center, dtype=float)
                                    - before))

    far = _travelled(entry_eye)
    deep = _travelled(SCENE_CENTRE + np.array([0.1, 0.0, 0.0]))
    away = _travelled(entry_eye + np.array([5.0, 0.0, 0.0]))
    chk("the fly step shrinks as the eye dives into the cloud",
        far > 0.0 and deep < far * 0.25,
        "travelled %.5f at the entry pose, %.5f at 0.1 from the centre"
        % (far, deep))
    chk("flight never speeds up as the eye moves away from the cloud",
        away <= far * 1.05,
        "travelled %.5f at entry, %.5f five units further out" % (far, away))

    def _coast(eye):
        cam.center = tuple(eye)
        cam._acc = np.zeros(6)
        cam._brake = np.zeros(6)
        cam._speed = np.zeros(6)
        cam._acc[0] = 1.0
        for _ in range(60):  # hold W long enough to reach terminal speed
            cam.on_timer(SimpleNamespace(dt=0.01))
        cam._acc[0] = 0.0
        total = 0.0
        for _ in range(1000):
            before = np.asarray(cam.center, dtype=float)
            cam.on_timer(SimpleNamespace(dt=0.01))
            total += float(np.linalg.norm(np.asarray(cam.center) - before))
        return total

    coast = _coast(entry_eye)
    chk("the camera stops soon after a fly key is released",
        coast < 0.1,
        "coasted %.4f of a 1.0-wide cube after release" % coast)

    # The mode keys. F11 and the button are the same action by construction
    # (the key calls the button), so this only has to prove the key reaches it
    # and that Escape leaves free-fly before anything else claims it.
    from app.ui.window import (FLY_HINT_TEXT, MODE_EXIT_KEY, MODE_EXIT_KEY_HELP,
                         MODE_TOGGLE_KEY, MODE_TOGGLE_KEY_HELP, VIEW_MODES)
    win.mode_toggle.setChecked(False)
    app.processEvents()
    chk("the free-fly hint is hidden in Regular mode",
        not win.fly_hint.isVisible() and win.canvas.is_fly is False,
        "hint visible=%s is_fly=%s" % (win.fly_hint.isVisible(),
                                       win.canvas.is_fly))
    # Each mode's help names the key that acts *in that mode*: F11 switches out
    # of either, and Escape is the advertised way out of free-fly. Asserted per
    # mode, because a help that named both everywhere would be claiming Escape
    # leaves Regular mode -- which it does not, and should not: it falls
    # through to a popover or the window.
    regular_help = win.mode_toggle.toolTip()
    _press_key(win, MODE_TOGGLE_KEY)
    app.processEvents()
    on = (win.canvas.is_fly, win.mode_toggle.isChecked(),
          win.mode_toggle.text(), win.fly_hint.isVisible(),
          win.fly_hint_label.text())
    fly_help = win.mode_toggle.toolTip()
    _press_key(win, MODE_EXIT_KEY)
    app.processEvents()
    off = (win.canvas.is_fly, win.mode_toggle.isChecked(),
           win.mode_toggle.text(), win.fly_hint.isVisible())
    chk("F11 enters free-fly and Escape leaves it, by the advertised keys",
        on == (True, True, VIEW_MODES[True][0], True, FLY_HINT_TEXT)
        and off == (False, False, VIEW_MODES[False][0], False),
        "after %s: %r | after %s: %r" % (MODE_TOGGLE_KEY, on, MODE_EXIT_KEY, off))

    # The keys have to be *ours*. vispy's keys="interactive" preset binds F11 to
    # fullscreen and Escape to "close the canvas", and its handler does not
    # consult `handled`, so a binding that is merely outranked still fires: the
    # engine would toggle to fullscreen on F11 and vanish on Escape. Emitted as
    # a real key event, because a test that called _on_key directly would never
    # see the competing handler at all.
    #
    # The binding list is asserted because the side effects cannot be: going
    # fullscreen and closing a window are window-manager behaviours, and the
    # offscreen platform this runs under silently ignores both. What *is*
    # observable is that the engine's own keys win -- the mode toggles on F11,
    # Escape leaves it, and the window survives both.
    _press_key(win, MODE_TOGGLE_KEY)
    app.processEvents()
    fs_after_f11 = win.canvas.fullscreen
    still_open = win.isVisible()
    _press_key(win, MODE_EXIT_KEY)
    app.processEvents()
    vispy_bindings = sorted(getattr(win.canvas, "_keys_check", {}) or {})
    chk("the mode keys are the engine's, not vispy's interactive preset",
        not vispy_bindings and fs_after_f11 is False and still_open
        and win.isVisible(),
        "canvas key bindings=%s | fullscreen after F11=%s | open after "
        "Escape=%s" % (vispy_bindings, fs_after_f11, win.isVisible()))
    # The middle step of the Escape escalation -- an open popover is closed
    # before anything else claims the key -- is asserted by "Escape dismisses
    # the open popover" above, and the last step (the window) is not asserted at
    # all: closing the window under test would end the run.
    chk("the mode toggle's help names the keys that work in that mode",
        MODE_TOGGLE_KEY_HELP in regular_help
        and MODE_TOGGLE_KEY_HELP in fly_help
        and MODE_EXIT_KEY_HELP in fly_help
        and MODE_EXIT_KEY_HELP in FLY_HINT_TEXT,
        "Regular names %s=%s | Free-Fly names %s=%s, %s=%s | hint names %s=%s"
        % (MODE_TOGGLE_KEY_HELP, MODE_TOGGLE_KEY_HELP in regular_help,
           MODE_TOGGLE_KEY_HELP, MODE_TOGGLE_KEY_HELP in fly_help,
           MODE_EXIT_KEY_HELP, MODE_EXIT_KEY_HELP in fly_help,
           MODE_EXIT_KEY_HELP, MODE_EXIT_KEY_HELP in FLY_HINT_TEXT))
    # The rule bar sits along the bottom edge, so both corner overlays ride in
    # transparent hosts lifted above it. The hint is hidden in Regular mode, and
    # a hidden widget keeps a default geometry, so switch free-fly on first or
    # the intersection test would measure a rectangle that is never drawn. Each
    # overlay's rect is taken in the cell's coordinates, because the hosts, not
    # the cell, are now the parents.
    win.mode_toggle.setChecked(True)
    app.processEvents()
    app.processEvents()
    from PySide6.QtCore import QRect

    def _cell_rect(widget):
        tl = widget.mapTo(cell, widget.rect().topLeft())
        br = widget.mapTo(cell, widget.rect().bottomRight())
        return QRect(tl, br)

    hint_rect = _cell_rect(win.fly_hint)
    insp_rect = _cell_rect(win.insp)
    bar_rect = _cell_rect(win.rule_bar)
    chk("the free-fly hint is a mouse-transparent overlay above the bar",
        win.fly_hint.isVisible()
        and win.fly_hint.parentWidget() is win.hint_holder
        and win.hint_holder.parentWidget() is cell
        and win.fly_hint.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        and not hint_rect.intersects(bar_rect)
        and not hint_rect.intersects(insp_rect),
        "hint %s, rule bar %s, inspector %s"
        % (hint_rect, bar_rect, insp_rect))

    chk("inspector still floats bottom-right",
        win.insp.parentWidget() is win.insp_holder
        and win.insp_holder.parentWidget() is cell
        and abs(win.insp_holder.geometry().right() - cell.width()) <= 2
        and win.insp.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents),
        "holder=%s mouse-transparent=%s"
        % (win.insp_holder.geometry(),
           win.insp.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)))

    # ---- the overlay hosts must not paint --------------------------------
    # Every overlay shares the cell with the canvas and with the others, and
    # the inspector's host is taller than the inspector -- the clearance is a
    # bottom margin inside it -- so an opaque host sits squarely over the count
    # box in the lower-right corner. `QWidget#overlayHost` is what stops it.
    #
    # A fresh host is built through the same factory the window uses, and
    # sampled against a parent painted a colour the theme never uses. NOT the
    # canvas: the offscreen platform has no GL context, so the canvas paints
    # its own background -- the same colour as the panel a host would cover it
    # with -- and a painted host and a transparent one would look alike.
    from PySide6.QtWidgets import QLabel, QWidget
    from app.ui import theme as _theme_mod

    held = app.styleSheet()
    app.setStyleSheet(_theme_mod.load_qss(_theme_mod.active_theme())
                      + "\nQWidget#probeParent { background: #ff00ff; }\n")
    try:
        # Built through the same factory the window uses, and read in the
        # clearance strip BELOW the child: the host hugs its content, so that
        # strip is the only part of it that is host and nothing else.
        _clearance = 30
        _child = QLabel("probe")
        _fresh = win.popover_manager.lift_above_bar(_child, _clearance)
        _parent = QWidget()
        _parent.setObjectName("probeParent")
        _parent.setFixedSize(200, 200)
        _fresh.setParent(_parent)
        _parent.show()
        app.processEvents()
        _hg = _fresh.geometry()
        _cy = _child.mapTo(_fresh, _child.rect().topLeft()).y() + _child.height()
        _host_px = _parent.grab().toImage().pixelColor(
            _hg.x() + _hg.width() // 2, _cy + _clearance // 2).name()
        _parent.hide()
    finally:
        app.setStyleSheet(held)
        app.processEvents()

    _live = [getattr(win, n).objectName() for n in
             ("count_holder", "hint_holder", "insp_holder", "help_holder")
             if getattr(win, n, None) is not None]

    chk("every overlay host is named and paints nothing over what it covers",
        _host_px == "#ff00ff"
        and _fresh.objectName() == "overlayHost"
        and _live and all(n == "overlayHost" for n in _live),
        "fresh=%s/%s live=%s" % (_fresh.objectName(), _host_px, _live))

    win.mode_toggle.setChecked(False)
    app.processEvents()
