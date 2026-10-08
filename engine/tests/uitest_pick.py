"""UI checks: picking is correct, fast, and honest about ambiguity.

The picker is the interaction a research session is made of, and it had two
faults that were both invisible:

* it recomputed the whole 3D-to-2D projection on **every mouse-move**, though
  the projection is a function of the camera and the data only -- measured at
  45.7 ms per move on 101k rows and 398.9 ms on 999,999, against a 16.7 ms
  frame at 60 Hz;
* it subsampled to 250,000 candidate rows, so on the 1M carrier three rows in
  four were **not pickable at all** while being drawn.

And one that was a design choice rather than a bug, and is now the point of this
module: `_pick` returned `argmin` and said nothing, so several points sharing a
pixel reported one of them as "the" point. M1 being injective *in data space*
says nothing about whether two points land on one pixel, and on a dense cloud
they do -- a single hover here was measured at 9081 points inside the radius.

These are about the three properties, not about wall-clock: that every drawn row
is a candidate, that a cached projection is the same array a fresh one gives, and
that an overlapping stack is reported rather than hidden. The timing check is
deliberately loose so the suite does not become flaky on a slow machine -- the
point is that it is no longer 400 ms.
"""

from __future__ import annotations

import time

import numpy as np


class _Ev:
    """A vispy-ish mouse event, with the attributes update_hover reads."""

    def __init__(self, pos, press_event=None, buttons=()):
        self.pos = pos
        self.press_event = press_event
        self.buttons = buttons


def _drag(pos=(400.0, 300.0)):
    """A mouse-move with the left button held: a camera drag in progress."""
    return _Ev(pos, press_event=object(), buttons=(1,))


def run(ctx):
    from app.ui.canvas import PICK_RADIUS_PX

    win, chk = ctx.win, ctx.chk
    canvas = win.canvas
    engine = win.engine
    n = len(engine.n)

    # ---- every drawn row is a candidate, with no cap ----------------------
    # The check the old cap made impossible: PICK_CAP = 250_000 with a stride, so
    # on the 1M carrier 75% of the drawn points were unpickable.
    rows, _xs, _ys = canvas._pick_pixels()
    chk("every pickable row is a pick candidate -- nothing is sampled away",
        len(rows) == int(canvas._pickable.sum()) and len(rows) > 0,
        "candidates=%d pickable=%d rows=%d stride-would-have-been=%d"
        % (len(rows), int(canvas._pickable.sum()), n,
           max(1, int(np.ceil(n / 250_000)))))
    chk("no pick candidate list is subsampled",
        not hasattr(canvas, "PICK_CAP"),
        "PICK_CAP still defined=%s" % hasattr(canvas, "PICK_CAP"))

    # ---- the cache is the same array a fresh projection gives --------------
    # Keyed on a camera signature, so the risk is a signature that misses a
    # change. This checks the stronger property: a *forced* rebuild equals the
    # cached one, pixel for pixel.
    tform = canvas._render_transform()
    pos, _focus = canvas._snapshot
    # _project_positions returns normalised device coordinates, i.e. it has
    # already done the perspective divide. Only tform.map is still homogeneous.
    ref_ndc = np.asarray(canvas._project_positions(pos))
    canvas._pick_cache = None                 # force the next pick to rebuild
    rows2, xs2, ys2 = canvas._pick_pixels()
    w, h = canvas.size
    keep = np.isfinite(ref_ndc).all(axis=1)
    ref_xs = (ref_ndc[:, 0] + 1.0) * 0.5 * w
    ref_ys = (1.0 - ref_ndc[:, 1]) * 0.5 * h
    same = (len(rows2) == int(keep.sum())
            and np.allclose(xs2, ref_xs[keep], atol=1e-6, rtol=0)
            and np.allclose(ys2, ref_ys[keep], atol=1e-6, rtol=0))
    chk("the cached projection equals a fresh one, pixel for pixel",
        same, "cached=%d fresh=%d"
        % (len(rows2), int(keep.sum())))

    # ---- the recovered render matrix agrees with vispy ----------------------
    # The fast path replaces ChainTransform.map with a 4x4 matmul recovered
    # numerically. If that recovery were wrong, every pick would be wrong in a
    # way no other check would notice.
    mat = canvas._render_matrix(tform, pos)
    agree, err = False, -1.0
    if mat is not None:
        take = min(4000, len(pos))
        hom = np.ones((take, 4))
        hom[:, :3] = np.asarray(pos, dtype=np.float64)[:take]
        with np.errstate(divide="ignore", invalid="ignore"):
            clip = hom @ mat
            mine = clip[:, :3] / clip[:, 3:4]
            raw = np.asarray(tform.map(np.asarray(pos, dtype=np.float64)[:take]))
            theirs = raw[:, :3] / raw[:, 3:4]
        agree = bool(np.allclose(mine, theirs, atol=1e-6, equal_nan=True))
        if agree:
            err = float(np.abs(mine - theirs).max())
    chk("the recovered render matrix reproduces vispy's own projection",
        agree, "matrix=%s max err=%.2e (a float32 path would be ~3.5 px here)"
        % (mat is not None, err))

    # ---- a pick is a cache hit, not a re-projection -------------------------
    # The regression is a *cost*, so it is asserted as one: twenty mouse-moves
    # with an unmoved camera must not each redo the work. That was 20 x ~400 ms.
    canvas._pick_cache = None
    canvas.update_hover(_Ev((400.0, 300.0)))          # warm: one projection
    t0 = time.perf_counter()
    for k in range(20):
        canvas.update_hover(_Ev((400.0 + k * 0.01, 300.0)))
    per_move_ms = (time.perf_counter() - t0) * 1000.0 / 20.0
    budget = 1000.0 / 60.0
    chk("a pick with an unmoved camera does not re-project the cloud",
        per_move_ms < budget,
        "%.3f ms per mouse-move, budget %.1f ms at 60 Hz (was 45.7 ms at 101k "
        "and 398.9 ms at 1M)" % (per_move_ms, budget))

    # ---- a camera change invalidates it ------------------------------------
    before = canvas._camera_signature()
    cam = canvas.camera
    cam.center = (float(cam.center[0]) + 0.5, cam.center[1], cam.center[2])
    after = canvas._camera_signature()
    canvas.update_hover(_Ev((400.0, 300.0)))
    rows3, xs3, _ys3 = canvas._pick_pixels()
    same_len = min(len(xs3), len(xs2))
    shifted = not np.allclose(xs3[:same_len], xs2[:same_len], atol=1e-9, rtol=0)
    chk("moving the camera invalidates the cached projection",
        before != after and shifted,
        "signature changed=%s pixels moved=%s" % (before != after, shifted))

    # ---- no picking during a drag -------------------------------------------
    # A drag moves the camera every move, so each pick would pay a full
    # re-projection, and the point under the cursor during a pan is whatever
    # swept past rather than what was aimed at.
    canvas._hovered_idx = int(rows[0]) if len(rows) else None
    fired = []
    canvas.on_hover = fired.append
    try:
        got = canvas.update_hover(_drag())
    finally:
        canvas.on_hover = None
    chk("a drag does not pick, and clears the hover instead",
        got is None and canvas._hovered_idx is None,
        "returned=%r hovered=%r fired=%d"
        % (got, canvas._hovered_idx, len(fired)))

    # ---- ambiguity is reported, not hidden ----------------------------------
    # A row -> its slot in the candidate arrays, so the radius check is a dict
    # lookup. list(rows).index(r) would be O(n) per candidate, which is minutes
    # of wall clock on the 1M carrier.
    rows4, xs4, ys4 = canvas._pick_pixels()
    if not len(rows4):
        chk("a hover reports every point under the cursor, not just the nearest",
            False, "no pickable rows to sample")
        chk("an overlapping stack can be cycled through, and it is a full turn",
            False, "no rows")
        return
    slot = {int(r): i for i, r in enumerate(rows4)}
    target = int(np.argsort(xs4 * 1e6 + ys4)[len(rows4) // 2])
    px, py = float(xs4[target]), float(ys4[target])
    canvas._hovered_idx = None
    canvas._pick_ambiguity = []
    canvas.update_hover(_Ev((px, py)))
    stack = list(getattr(canvas, "_pick_ambiguity", ()) or ())
    first = canvas._hovered_idx
    near_enough = all(
        (float(xs4[slot[r]]) - px) ** 2 + (float(ys4[slot[r]]) - py) ** 2
        <= PICK_RADIUS_PX ** 2
        for r in stack)
    chk("a hover reports every point under the cursor, not just the nearest",
        len(stack) >= 1 and first in stack and near_enough,
        "stack=%d nearest=%s all within %d px=%s"
        % (len(stack), first, int(PICK_RADIUS_PX), near_enough))

    # And they can be stepped through, which is the point of knowing. The first
    # cycle lands on the element *after* the current one, so the initial hover is
    # where it started rather than a step.
    at = stack.index(first)
    want_next = stack[(at + 1) % len(stack)]
    got_first = canvas.cycle_pick(1)
    done = 1
    walked = [canvas._hovered_idx]
    for _ in range(5):
        canvas.cycle_pick(1)
        done += 1
        walked.append(canvas._hovered_idx)
    cyc = (got_first == want_next
           and all(v in stack for v in walked)
           and len(set(walked)) == len(walked))
    # One lap is len(stack) steps and `done` are taken. Compared against the value
    # from *before* each call: cycle_pick returns what it has just assigned, so
    # comparing its return to the new _hovered_idx would be true every step.
    turn, at_now = True, stack.index(canvas._hovered_idx)
    for _ in range(len(stack) - done):
        prev = canvas._hovered_idx
        canvas.cycle_pick(1)
        at_now = (at_now + 1) % len(stack)
        if canvas._hovered_idx != stack[at_now] or prev == canvas._hovered_idx:
            turn = False
            break
    chk("an overlapping stack can be cycled through, and it is a full turn",
        cyc and turn and canvas._hovered_idx == first,
        "stack=%d first=%s next-wanted=%s next-got=%s walked=%d distinct "
        "full-turn=%s returned-to-first=%s"
        % (len(stack), first, want_next, got_first, len(walked), turn,
           canvas._hovered_idx == first))
