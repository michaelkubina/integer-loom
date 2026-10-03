"""UI checks: keyboard panning -- the arrows and their letter aliases.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, chk = ctx.win, ctx.chk
    from uitest import _qt_key, _pan_delta
    # --- keyboard panning ---------------------------------------------------
    # WASD and the arrows, as two names for one table. The direction cannot be
    # asserted to match what a person sees on screen, so what is pinned is
    # coherence: every pan key moves the camera, the arrows and their letters
    # agree, opposed keys are exact negatives, and vertical is not a copy of
    # horizontal. See UI_RULES.md section 6 for the direction itself.
    import numpy as np
    win.canvas.camera.azimuth = 0.0
    win.canvas.camera.elevation = 0.0
    pan = {k: _pan_delta(win, k)
           for k in ("a", "d", "w", "s", "Left", "Right", "Up", "Down")}
    chk("every pan key moves the camera",
        all(np.any(np.abs(v) > 1e-12) for v in pan.values()),
        "dead=%s" % [k for k, v in pan.items() if not np.any(np.abs(v) > 1e-12)])
    aliases = all(np.allclose(pan[a], pan[b]) for a, b in
                  (("a", "Left"), ("d", "Right"), ("w", "Up"), ("s", "Down")))
    chk("the arrows pan the same way as their letters",
        aliases, "a/Left=%s d/Right=%s w/Up=%s s/Down=%s"
        % tuple(np.allclose(pan[a], pan[b])
                for a, b in (("a", "Left"), ("d", "Right"),
                             ("w", "Up"), ("s", "Down"))))
    opposed = all(np.allclose(pan[a], -pan[b]) for a, b in
                  (("a", "d"), ("w", "s"), ("Left", "Right"), ("Up", "Down")))
    chk("opposed pan keys move opposite ways",
        opposed, "a/d=%s w/s=%s Left/Right=%s Up/Down=%s"
        % tuple(np.allclose(pan[a], -pan[b])
                for a, b in (("a", "d"), ("w", "s"),
                             ("Left", "Right"), ("Up", "Down"))))
    # w and a must differ from each other, or "vertical" is doing nothing
    # distinct from horizontal and the pair is mislabelled.
    chk("vertical panning is not a copy of horizontal",
        not np.allclose(pan["w"], pan["a"]),
        "w=%s a=%s" % (np.round(pan["w"], 6), np.round(pan["a"], 6)))

    # The case trap, pinned. vispy's Qt backend sends a letter as chr(<Qt
    # code>) -- upper case -- because its KEYMAP has no letters, so a pan table
    # written in lower case silently matches nothing. WASD flew in Free-Fly (the
    # FlyCamera's own keymap is upper case) and did not pan here, which is the
    # whole of "WASD does nothing in Regular mode". The engine lower-cases a
    # single-character key name, and this asserts the delivered name really is
    # upper case so the reason cannot be quietly forgotten.
    delivered = _qt_key("a")
    _pan_delta(win, "a")
    chk("a pan key pans even though the platform sends it upper case",
        getattr(delivered, "name", None) == "A"
        and np.any(np.abs(_pan_delta(win, "a")) > 1e-12),
        "platform delivers key.name=%r for 'a' (the attribute _on_key reads); "
        "a lower-case table would never match it" % getattr(delivered, "name", None))
