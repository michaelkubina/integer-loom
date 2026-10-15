"""UI checks: two searches in one field, and the two ways to draw a highlight.

Sliced out of _ui_checks in main.py, which was one 1,285-line function holding
every concern in the engine. Each module gets the window, the app and a check
callback from uitest.Ctx; the assertions are unchanged.
"""

import numpy as np


def _drawn(layer):
    """(rows, mean face colour) currently uploaded to a Markers layer.

    Read off the visual's `_data`, the structured array vispy actually uploads,
    one record per vertex. Two earlier readings were both wrong and both reported
    zero for a layer that had points on it: `layer._pos` is the STRING "pos",
    because a visual names its attributes rather than storing them, and a
    Markers has no `_commands`.

    A layer that was never drawn holds `_NONE_POS` -- one record, size 0, colour
    black -- rather than being empty, so a count of 1 with an invisible layer is
    "nothing there" and has to be read as 0.

    The colour is a_**_bg**_color, not a_fg_color. With edge_width 0 the face
    colour is painted through the BACKGROUND swatch and the foreground is left
    black: reading a_fg_color reported [0,0,0,0] for a layer holding 5133 white
    marks. A mean is returned so a check can say `min > 0.9`; the array is kept
    for a check that wants every row.
    """
    data = getattr(layer, "_data", None)
    if data is None or len(data) == 0:
        return 0, None
    names = data.dtype.names or ()
    for need in ("a_position", "a_bg_color", "a_size"):
        if need not in names:
            raise AssertionError(
                "Markers._data has no %r, so _drawn cannot probe this layer; "
                "fields are %s" % (need, list(names)))
    if not layer.visible:
        return 0, None
    face = np.asarray([tuple(r["a_bg_color"]) for r in data], dtype=np.float64)
    return len(data), face


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    canvas, engine = win.canvas, win.engine
    n_rows = len(engine.n)

    def _restore():
        win.rule_edit.setText("")
        win._apply_rule()
        win.mode_showhide.setChecked(True)
        app.processEvents()

    # ---- Focus mode: reduced set normal, highlight white -------------------
    # Two rules chosen so both populations are non-empty. `n % 2` splits the
    # carrier in half; `Omega == 2` keeps about a quarter, so the reduced-only
    # population is large and the marked one is not the whole set.
    win.rule_edit.setText("filter(n % 2 == 0) and highlight(Omega == 2)")
    # _apply_rule(), not processEvents(). The field's debounce timer is a real
    # timer: processEvents() pumps the event queue but does not wait out a 250ms
    # interval, so a rule set this way can still be the previous one when the
    # checks below read it. Every other suite that types into the field calls
    # _apply_rule directly, and this one has to as well -- the failure is silent
    # and looks exactly like a renderer bug.
    win._apply_rule()
    app.processEvents()
    win.mode_showhide.setChecked(True)
    app.processEvents()
    focus = engine.focus_mask()
    hl = engine.highlight_mask()
    n_focus = 0 if focus is None else int(focus.sum())
    n_hl = 0 if hl is None else int(hl.sum())
    # The backdrop holds the REDUCED SET in Context mode and nothing in Focus
    # mode. It was the complement of the focus before, which is the whole reason
    # the mode had to be redefined rather than renamed.
    bd_n, _ = _drawn(canvas.backdrop_layer)
    chk("Focus mode draws no backdrop, and the two populations are separate",
        n_focus > 0 and n_hl > 0 and n_hl < n_focus
        and bd_n == 0 and not canvas.backdrop_layer.visible,
        "focus=%d highlighted=%d reduced-only=%d backdrop-rows=%d visible=%s"
        % (n_focus, n_hl, n_focus - n_hl, bd_n, canvas.backdrop_layer.visible))

    # The excluded set is never drawn in EITHER mode. This is the claim the
    # redefinition exists for, so it is checked as a count and not inferred from
    # the backdrop being empty.
    chk("the excluded set is not drawn in Focus mode",
        0 < n_focus < n_rows,
        "drawn=%d excluded=%d of %d" % (n_focus, n_rows - n_focus, n_rows))

    # ---- Focus mode: the channels hold the reduced set, minus the marks ----
    # The class channels are alive for their unmarked members here: that is
    # what "drawn normally" means. The marked points belong to marked_layer
    # alone in both modes -- a point in both would render as two overlapping
    # translucent discs, which reads as brighter rather than as marked.
    mk_f, _ = _drawn(canvas.marked_layer)
    # Counted by POSITION as well as by rows. The channel rows are
    # focus - marked by construction, so a rows-only check passes even when the
    # marked rows are also drawn by their class channel. Compared as float32
    # hex keys rather than by broadcasting: the obvious
    # `isclose(marked[:, None, :], pos[None, :, :])` is a
    # (41538, 161102, 3) array, which is 150 GiB and raised MemoryError. Set
    # intersection on a rounded key is O(n) and asks the same question.
    marked_n = np.asarray(
        canvas._norm(canvas.engine.coordinates())[
            np.asarray(canvas.populations["marked"], int)],
        dtype=np.float32) if len(canvas.populations["marked"]) else np.zeros((0, 3), np.float32)
    marked_keys = {tuple(np.round(p, 4)) for p in marked_n}
    ch_rows = 0
    ch_drawn = 0
    for mk in canvas.markers.values():
        if not mk.visible:
            continue
        data = getattr(mk, "_data", None)
        if data is None or len(data) == 0:
            continue
        ch_rows += len(data)
        pos = np.asarray([tuple(r["a_position"]) for r in data],
                         dtype=np.float32)
        ch_drawn += sum(1 for p in pos if tuple(np.round(p, 4)) in marked_keys)
    chk("Focus draws the reduced set in channels, minus the marked points",
        mk_f == n_hl and ch_rows == n_focus - n_hl and ch_drawn == 0,
        "marked-layer=%d highlighted=%d channel-rows=%d want=%d "
        "channel-copies-of-marked=%d"
        % (mk_f, n_hl, ch_rows, n_focus - n_hl, ch_drawn))

    # ---- Context mode: reduced set faint, highlight over it ---------------
    win.mode_highlight.setChecked(True)
    app.processEvents()
    bd_n, bd_col = _drawn(canvas.backdrop_layer)
    mk_n, mk_col = _drawn(canvas.marked_layer)
    # The faint layer is the reduced set MINUS the marked points. Not the
    # reduced set: those are drawn by the marked layer. Not the complement
    # either, which is the old behaviour.
    chk("Context mode fades the reduced set, not the whole carrier",
        bd_n == (n_focus - n_hl) and 0 < bd_n < n_rows
        and canvas.backdrop_layer.visible,
        "backdrop=%d want=%d (focus %d - highlighted %d), carrier=%d"
        % (bd_n, n_focus - n_hl, n_focus, n_hl, n_rows))

    # ---- Context mode: the channels stand down over the backdrop ----------
    # The unmarked reduced set is the backdrop's alone. A channel disc left on
    # at full opacity sits over the faint one, and the screen reads as Focus
    # while the backdrop still holds exactly the right rows -- which is why
    # this counts the channels and not just the backdrop.
    ch_rows = 0
    for mk in canvas.markers.values():
        if not mk.visible:
            continue
        data = getattr(mk, "_data", None)
        if data is not None:
            ch_rows += len(data)
    chk("Context fades the reduced set: no channel draws over the backdrop",
        ch_rows == 0 and mk_n == n_hl,
        "channel-rows=%d marked-layer=%d highlighted=%d"
        % (ch_rows, mk_n, n_hl))

    # The mark is white in both modes, and near-opaque: turbo reaches yellow and
    # red at the top of its ramp, and a translucent mark vanishes into both.
    chk("the highlight is a near-white, opaque mark on every row",
        mk_col is not None and bool((mk_col[:, :3] > 0.9).all())
        and bool((mk_col[:, 3] > 0.9).all()),
        "min-rgb=%s min-alpha=%s" % (None if mk_col is None
                                     else np.round(mk_col[:, :3].min(axis=0), 3),
                                     None if mk_col is None
                                     else round(float(mk_col[:, 3].min()), 3)))

    # ---- a mode toggle changes the paint, not the frame --------------------
    # Two things here are load-bearing, and a mutation check is what proved it.
    #
    # The camera is moved off the reset pose FIRST, and the check insists on
    # it. reset_view() re-fits to the unit cube, so a toggle measured from the
    # default pose passes whether or not it re-framed -- which is exactly the
    # bug, seen once and then looking stable.
    #
    # The toggle selects the OTHER radio rather than unchecking this one. The
    # pair is exclusive, and Qt silently refuses to uncheck the checked button:
    # setChecked(False) leaves the group as it was and emits no toggled at all,
    # so the handler never ran and the check passed whatever the code did.
    def _pose(cam):
        return (np.asarray(cam.center, dtype=np.float64).copy(),
                float(cam.scale_factor))

    def _switch_mode():
        target = (win.mode_showhide if win.mode_highlight.isChecked()
                  else win.mode_highlight)
        target.setChecked(True)
        app.processEvents()

    cam = canvas.camera
    cam.center = (0.31, 0.62, 0.93)
    cam.scale_factor = 2.5
    app.processEvents()
    before = _pose(cam)
    off_reset = (not np.allclose(np.asarray(cam.center, dtype=np.float64),
                                 (0.5, 0.5, 0.5))
                 and abs(float(cam.scale_factor) - 2.5) < 1e-9)
    _switch_mode()
    after = _pose(cam)
    chk("switching display mode does not move the camera",
        off_reset and np.allclose(before[0], after[0])
        and abs(before[1] - after[1]) < 1e-9,
        "moved-off-reset=%s before=%s after=%s"
        % (off_reset, np.round(before[0], 3), np.round(after[0], 3)))

    # The same, in free-fly, where reset_view() restores the pose captured on
    # entering the mode rather than fitting to the cube -- so the loss is
    # everything flown since entering, not a pan.
    #
    # Asserted as an OFFSET from the entry pose, not as the raw centre. A
    # refresh nudges this camera very slightly even with nothing switched -- it
    # is perspective and re-fits where the orthographic turntable does not -- so
    # an exact equality would fail on behaviour that has nothing to do with the
    # toggle. The tolerance is a quarter of the offset itself, which the
    # observed nudge sits well inside and the teleport nowhere near.
    win.mode_toggle.setChecked(True)
    app.processEvents()
    fly = canvas.fly_camera
    fly.center = (5.0, -3.0, 2.0)
    fly.scale_factor = 4.0
    app.processEvents()
    entry = np.asarray(canvas._fly_entry[1], dtype=np.float64)
    off_before = _pose(fly)[0] - entry
    span = float(np.linalg.norm(off_before))
    off_reset = (not np.allclose(_pose(fly)[0], entry)
                 and abs(float(fly.scale_factor) - 4.0) < 1e-9)
    _switch_mode()
    off_after = _pose(fly)[0] - entry
    drift = float(np.linalg.norm(off_after - off_before))
    chk("switching display mode does not teleport the free-fly camera",
        off_reset and span > 1.0 and drift < 0.25 * span,
        "moved-off-entry=%s offset=%.2f drift=%.2f budget=%.2f"
        % (off_reset, span, drift, 0.25 * span))

    # Leave the window as the checks below expect it: Context, Regular, and
    # the toggle back where it started.
    win.mode_toggle.setChecked(False)
    app.processEvents()
    win.mode_highlight.setChecked(True)
    app.processEvents()

    # ---- a highlight naming only excluded points marks nothing ------------
    # The intersection is done in the engine, so this cannot be a rendering
    # accident: it holds whichever mode is showing.
    win.rule_edit.setText("filter(n > %d) and highlight(n < 100)" % (n_rows - 10))
    win._apply_rule()
    app.processEvents()
    hl2 = engine.highlight_mask()
    bd2, _ = _drawn(canvas.backdrop_layer)
    mk2, _ = _drawn(canvas.marked_layer)
    f2 = engine.focus_mask()
    chk("a highlight outside the reduced set marks nothing, in either mode",
        hl2 is not None and int(hl2.sum()) == 0 and mk2 == 0
        and bd2 == (0 if f2 is None else int(f2.sum())),
        "highlight=%s marked-layer=%d backdrop=%d focus=%s"
        % ("None" if hl2 is None else int(hl2.sum()), mk2, bd2,
           "None" if f2 is None else int(f2.sum())))

    # ---- no highlight at all: the backdrop IS the reduced set -------------
    # Not the carrier, and not nothing. This is the state the field opens in,
    # so it is the one a reader meets first.
    win.rule_edit.setText("filter(n % 2 == 0)")
    win._apply_rule()
    app.processEvents()
    hl3 = engine.highlight_mask()
    f3 = engine.focus_mask()
    bd3, _ = _drawn(canvas.backdrop_layer)
    mk3, _ = _drawn(canvas.marked_layer)
    chk("with no highlight, Context fades exactly the reduced set",
        hl3 is None and f3 is not None and bd3 == int(f3.sum())
        and mk3 == 0 and bd3 < n_rows,
        "backdrop=%d focus=%s marked-layer=%d carrier=%d"
        % (bd3, "None" if f3 is None else int(f3.sum()), mk3, n_rows))

    _restore()
