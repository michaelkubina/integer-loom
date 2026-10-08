"""UI checks: the mouse-button schema (MOUSE_SCHEMA in window.py; UI_RULES.md section 7).

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    import numpy as np
    win, app, chk = ctx.win, ctx.app, ctx.chk
    from uitest import _mouse, _drag, _cam_state
    # --- the mouse-button schema (MOUSE_SCHEMA in window.py; UI_RULES.md §7) --
    # The buttons are taken from the declared table rather than typed in, so
    # editing the table edits the contract these checks hold instead of
    # quietly making them test a schema the engine no longer has. Each check
    # pushes real vispy events through the canvas, and each asserts both what
    # its gesture did and what it must not have touched: a schema where
    # left-drag also panned, or right-drag also zoomed, would pass a "did
    # something move" test and fails these.
    from app.ui.window import (MOUSE_SCHEMA, MOUSE_SCHEMA_BY_BUTTON, ROTATE_DEG_PER_PX,
                         ZOOM_DRAG_PER_PX, ZOOM_NOTCH, ZOOM_SCALE_MAX,
                         ZOOM_SCALE_MIN)
    from vispy.util import keys as vispy_keys

    # action -> the button the table gives it, defaulting to the id each action
    # was declared against. zoom-notch is absent on purpose: the wheel scroll is
    # not a drag and has no button to hold. The default is what makes a renamed
    # or reassigned action fail the check it belongs to, rather than raise
    # KeyError and abort the rest of the suite.
    BTN = {row["action"]: row["button"] for row in MOUSE_SCHEMA if row["button"]}
    BTN = {"rotate": 1, "pan": 2, "zoom-drag": 3, **BTN}
    AT = (700.0, 400.0)
    cam = win.canvas.camera
    chk("the orbit camera answers no mouse of its own",
        win.canvas.turntable.interactive is False,
        "turntable.interactive=%s" % win.canvas.turntable.interactive)

    # left-drag: rotate, and touch nothing else.
    before = _cam_state(cam)
    _drag(win, BTN["rotate"], (60.0, 30.0), at=AT)
    after = _cam_state(cam)
    want_az = before[0] - ROTATE_DEG_PER_PX * 60.0
    want_el = before[1] + ROTATE_DEG_PER_PX * 30.0
    chk("left-drag rotates and nothing else",
        abs(after[0] - want_az) < 1e-9 and abs(after[1] - want_el) < 1e-9
        and after[2:] == before[2:],
        "az/el %.3f/%.3f want %.3f/%.3f | zoom held=%s | centre held=%s"
        % (after[0], after[1], want_az, want_el, after[2] == before[2],
           after[3] == before[3]))

    # wheel: a stepped zoom, one fixed factor per notch, reversible by counting
    # notches rather than by pixels, and touching no other camera property.
    before = _cam_state(cam)
    _mouse(win, "mouse_wheel", AT, None, (), (), delta=(0.0, 1.0))
    _mouse(win, "mouse_wheel", AT, None, (), (), delta=(0.0, 1.0))
    zoomed = _cam_state(cam)
    _mouse(win, "mouse_wheel", AT, None, (), (), delta=(0.0, -2.0))
    back = _cam_state(cam)
    chk("the wheel zooms in notches, and only zooms",
        abs(zoomed[2] - before[2] / ZOOM_NOTCH ** 2) < 1e-12
        and abs(back[2] - before[2]) <= 1e-12 * before[2]
        and back[:2] == before[:2] and back[3] == before[3],
        "notch=%s after 2 notches=%.9f (want %.9f) | reversed to %.9f (want "
        "%.9f) | az/el/centre held=%s"
        % (ZOOM_NOTCH, zoomed[2], before[2] / ZOOM_NOTCH ** 2, back[2],
           before[2], back[:2] == before[:2] and back[3] == before[3]))

    # wheel-drag: the fractionless zoom. Three claims, because each is a
    # different way this could be got wrong:
    #   - continuous: the response to a pixel is a rate, not a notch, so the
    #     factor is not a power of the notch -- that is what "fractionless"
    #     has to mean if the wheel is the stepped one;
    #   - independent of the event rate: the total depends on how far the
    #     pointer went, not on how many move events it took (4 steps vs 1);
    #   - anchored: dragging back to where the button went down restores the
    #     scale factor exactly, which is what makes it reversible.
    before = float(cam.scale_factor)
    _drag(win, BTN["zoom-drag"], (0.0, 7.0), at=AT, steps=1)
    fine = float(cam.scale_factor)
    _drag(win, BTN["zoom-drag"], (0.0, -7.0), at=AT, steps=1)
    _drag(win, BTN["zoom-drag"], (0.0, 7.0), at=AT, steps=4)
    coarse = float(cam.scale_factor)
    _drag(win, BTN["zoom-drag"], (0.0, -7.0), at=AT, steps=3)
    restored = float(cam.scale_factor)
    want_fine = before * np.exp(ZOOM_DRAG_PER_PX * 7.0)
    notched = before * ZOOM_NOTCH ** -7
    chk("a wheel-button drag zooms fractionlessly",
        abs(fine - want_fine) < 1e-12 and abs(coarse - want_fine) < 1e-12
        and abs(fine / before - ZOOM_NOTCH ** -7) > 1e-3
        and abs(restored - before) < 1e-12,
        "1 move=%.9f 4 moves=%.9f want=%.9f | reversed=%.9f | a notched 7px "
        "would be %.9f" % (fine, coarse, want_fine, restored, notched))

    # right-drag: pan, and touch nothing else. A pan translates the camera; it
    # must not orbit it, which is the whole reason the button was given to pan.
    # It is anchored at the press like the rest of the schema, so the same drag
    # travels the same distance whether it arrives in one move or in four --
    # the old pan handler re-applied the offset from the press on every move,
    # so a four-event drag panned four times as far as the pointer went.
    before = _cam_state(cam)
    _drag(win, BTN["pan"], (60.0, 30.0), at=AT, steps=1)
    one = _cam_state(cam)
    _drag(win, BTN["pan"], (-60.0, -30.0), at=AT, steps=1)
    back = _cam_state(cam)
    _drag(win, BTN["pan"], (60.0, 30.0), at=AT, steps=4)
    four = _cam_state(cam)
    agree = all(abs(a - b) < 1e-12 for a, b in zip(four[3], one[3]))
    chk("right-drag pans once, and only translates",
        one[3] != before[3] and back[3] == before[3] and agree
        and four[:3] == before[:3],
        "centre %s -> %s -> %s (back to start=%s) | 1 move and 4 moves agree=%s"
        " | az/el/zoom held=%s"
        % (before[3], one[3], four[3], back[3] == before[3], agree,
           four[:3] == before[:3]))

    # And it must use both screen axes. A pan that dropped the vertical would
    # satisfy every claim above and still be a pan along one line.
    before = _cam_state(cam)
    _drag(win, BTN["pan"], (60.0, 0.0), at=AT, steps=1)
    across = _cam_state(cam)
    _drag(win, BTN["pan"], (-60.0, 0.0), at=AT, steps=1)
    _drag(win, BTN["pan"], (0.0, 30.0), at=AT, steps=1)
    down = _cam_state(cam)
    chk("the pan uses both screen axes",
        across[3] != before[3] and down[3] != before[3]
        and down[3] != across[3],
        "across=%s down=%s" % (across[3], down[3]))

    # Shift+left-drag is the schema's one alias: it re-points the left button
    # from rotation to pan. The bar's Pan toggle used to be the other one and
    # is gone, so left-drag on its own has to rotate unconditionally -- which is
    # already what "left-drag rotates and nothing else" asserts above, and is
    # restated here as the pair, since the alias is only meaningful against
    # what it overrides.
    before = _cam_state(cam)
    _drag(win, BTN["rotate"], (60.0, 30.0), at=AT)
    plain = _cam_state(cam)
    _drag(win, BTN["rotate"], (60.0, 30.0), at=AT,
          modifiers=(vispy_keys.SHIFT,))
    shifted = _cam_state(cam)
    chk("left-drag rotates, shift+left-drag pans",
        plain[:2] != before[:2] and plain[3] == before[3]
        and shifted[3] != plain[3] and shifted[:2] == plain[:2],
        "plain rotated=%s (panned=%s) | shift panned=%s (rotated=%s)"
        % (plain[:2] != before[:2], plain[3] != before[3],
           shifted[3] != plain[3], shifted[:2] != plain[:2]))

    # Gesture bookkeeping, which is where a schema that looks right on every
    # single drag still goes wrong in the hand.
    #
    # Two buttons down: the first owns the mouse. A second press must not hand
    # the camera a second action mid-drag, and the live drag must carry on from
    # its own anchor -- not from wherever the second button went down.
    before = _cam_state(cam)
    _mouse(win, "mouse_press", AT, BTN["rotate"], [BTN["rotate"]])
    _mouse(win, "mouse_press", AT, BTN["pan"],
           [BTN["rotate"], BTN["pan"]])
    _mouse(win, "mouse_move", (AT[0] + 80.0, AT[1] + 40.0),
           BTN["rotate"], [BTN["rotate"], BTN["pan"]])
    after = _cam_state(cam)
    chk("with two buttons down, the first one keeps the drag",
        abs(after[0] - (before[0] - ROTATE_DEG_PER_PX * 80.0)) < 1e-9
        and after[3] == before[3],
        "az %.3f (want %.3f) | panned instead=%s"
        % (after[0], before[0] - ROTATE_DEG_PER_PX * 80.0,
           after[3] != before[3]))
    _mouse(win, "mouse_release", (AT[0] + 80.0, AT[1] + 40.0),
           BTN["rotate"], [BTN["pan"]])

    # A move with nothing held is the pointer passing over the canvas, and it
    # must move nothing: it is not part of a gesture, whatever is still armed.
    before = _cam_state(cam)
    _mouse(win, "mouse_press", AT, BTN["rotate"], [BTN["rotate"]])
    _mouse(win, "mouse_move", (AT[0] + 60.0, AT[1] + 30.0), BTN["rotate"], [])
    after = _cam_state(cam)
    chk("a move with nothing held moves nothing", after == before,
        "camera moved with no button down: %s -> %s" % (before, after))
    _mouse(win, "mouse_release", (AT[0] + 60.0, AT[1] + 30.0), BTN["rotate"], [])

    # A release that never arrives -- the window lost focus mid-drag -- must not
    # leave a gesture armed against the next press. The stale one has to be
    # dropped and the new drag anchored where it started, not resumed from
    # wherever the pointer was when the gesture was abandoned.
    before = _cam_state(cam)
    _mouse(win, "mouse_press", AT, BTN["rotate"], [BTN["rotate"]])
    _mouse(win, "mouse_press", AT, BTN["pan"], [BTN["pan"]])
    _mouse(win, "mouse_move", (AT[0] + 60.0, AT[1] + 30.0),
           BTN["pan"], [BTN["pan"]])
    after = _cam_state(cam)
    chk("a press with no release in between re-anchors, it does not stack",
        after[3] != before[3] and after[:2] == before[:2] and after[2] == before[2],
        "stale rotate dropped=%s | the new pan ran=%s"
        % (after[:2] == before[:2], after[3] != before[3]))
    _mouse(win, "mouse_release", (AT[0] + 60.0, AT[1] + 30.0), BTN["pan"], [])

    # A button the schema does not name must do nothing at all. This is the
    # check against a handler written as "anything that is not a rotate pans",
    # and against a table edit that leaves an old binding behind.
    before = _cam_state(cam)
    _drag(win, 4, (60.0, 30.0), at=AT)
    _drag(win, 5, (60.0, 30.0), at=AT)
    chk("a button the schema does not name is dead",
        _cam_state(cam) == before, "back/forward drag moved the camera")

    # The zoom is bounded in both directions. A drag is continuous, so without
    # a bound one fast sweep would put the camera thousands of orders of
    # magnitude inside or outside the volume; the bound is reached by holding
    # still at the end of a sweep, never by overshooting and snapping back.
    _drag(win, BTN["zoom-drag"], (0.0, 20000.0), at=AT)
    top = float(cam.scale_factor)
    _drag(win, BTN["zoom-drag"], (0.0, -40000.0), at=AT)
    bottom = float(cam.scale_factor)
    chk("a zoom sweep stops at the declared bounds",
        top == ZOOM_SCALE_MAX and bottom == ZOOM_SCALE_MIN,
        "top=%.4g (max %.4g) | bottom=%.4g (min %.4g)"
        % (top, ZOOM_SCALE_MAX, bottom, ZOOM_SCALE_MIN))
    cam.scale_factor = before[2]

    # The table is the whole contract: every declared gesture is named in the
    # help, every action it declares is one the dispatch knows, and no two
    # buttons share an action -- two buttons on one action would be an
    # undeclared alias, and an undeclared alias is how a schema rots.
    actions = {row["action"] for row in MOUSE_SCHEMA}
    chk("every declared gesture is implemented and named",
        actions <= {"rotate", "pan", "zoom-notch", "zoom-drag"}
        and len(MOUSE_SCHEMA_BY_BUTTON) == len(set(MOUSE_SCHEMA_BY_BUTTON.values()))
        and all(row["gesture"] in win.nav_cluster.toolTip() for row in MOUSE_SCHEMA),
        "gestures=%s actions=%s aliased=%s"
        % ([row["gesture"] for row in MOUSE_SCHEMA], sorted(actions),
           len(MOUSE_SCHEMA_BY_BUTTON) != len(set(MOUSE_SCHEMA_BY_BUTTON.values()))))

    # Free fly keeps its own control set, so the orbit schema must be inert
    # there -- and live again on the way back.
    win.mode_toggle.setChecked(True)
    app.processEvents()
    before = _cam_state(win.canvas.turntable)
    _drag(win, BTN["pan"], (60.0, 30.0), at=AT)
    _drag(win, BTN["rotate"], (60.0, 30.0), at=AT)
    in_fly = _cam_state(win.canvas.turntable)
    win.mode_toggle.setChecked(False)
    app.processEvents()
    _drag(win, BTN["pan"], (60.0, 30.0), at=AT)
    out_fly = _cam_state(win.canvas.camera)
    chk("the orbit schema is inert in free fly, and live again after",
        in_fly == before and out_fly[3] != in_fly[3],
        "moved in fly=%s | pans again after=%s"
        % (in_fly != before, out_fly[3] != in_fly[3]))
