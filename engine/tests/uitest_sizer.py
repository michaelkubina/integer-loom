"""UI checks: the 5-step point-size stepper, and that no QSlider survived.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    from PySide6.QtWidgets import QSlider
    from app.ui.canvas import POINT_SIZE_DEFAULT_INDEX, POINT_SIZE_STEPS
    # --- no slider survived anywhere in the UI -----------------------------
    sliders = win.findChildren(QSlider)
    chk("no QSlider left in the UI", not sliders,
        "found %d: %s" % (len(sliders), [type(s).__name__ for s in sliders]))

    # --- the 5-step point-size stepper --------------------------------------
    names = [n for _, n in POINT_SIZE_STEPS]
    chk("starts on the default step",
        win.size_index == POINT_SIZE_DEFAULT_INDEX
        and win.canvas.point_size == float(POINT_SIZE_STEPS[POINT_SIZE_DEFAULT_INDEX][0]),
        "index=%d size=%.1fpx" % (win.size_index, win.canvas.point_size))
    chk("label shows the name only",
        win.size_value.text() == names[POINT_SIZE_DEFAULT_INDEX]
        and "px" not in win.size_value.text(),
        "label=%r tooltip=%r" % (win.size_value.text(), win.size_value.toolTip()))

    # Walk the whole scale up from the bottom with the + button, then back
    # down with -, recording the label before each step so the scale's first
    # and last entries are not missed.
    top = len(POINT_SIZE_STEPS) - 1
    win._set_size_index(0)
    app.processEvents()
    seen_names, seen_px = [win.size_value.text()], [win.canvas.point_size]
    for _ in range(top):
        win.size_plus.click()
        app.processEvents()
        seen_names.append(win.size_value.text())
        seen_px.append(win.canvas.point_size)
    chk("+ walks all five named steps in order",
        seen_names == names, " -> ".join(seen_names))
    chk("renderer size follows the label",
        [float(p) for p, _ in POINT_SIZE_STEPS] == seen_px,
        "px=%s" % seen_px)
    win.size_plus.click()
    app.processEvents()
    chk("+ clamps at the top and greys out",
        win.size_index == top and not win.size_plus.isEnabled()
        and win.size_minus.isEnabled(),
        "index=%d" % win.size_index)

    back = [win.size_value.text()]
    for _ in range(top):
        win.size_minus.click()
        app.processEvents()
        back.append(win.size_value.text())
    chk("- walks back down to the bottom",
        back == names[::-1], " -> ".join(back))
    win.size_minus.click()
    app.processEvents()
    chk("- clamps at the bottom and greys out",
        win.size_index == 0 and not win.size_minus.isEnabled(),
        "index=%d" % win.size_index)

    win._set_size_index(99)
    chk("out-of-range index clamps high", win.size_index == len(POINT_SIZE_STEPS) - 1,
        "index=%d" % win.size_index)
    win._set_size_index(-7)
    chk("out-of-range index clamps low", win.size_index == 0,
        "index=%d" % win.size_index)

    class _Key:
        def __init__(self, name):
            self.name = name

    class _Ev:
        def __init__(self, name):
            self.key = _Key(name)

    win._set_size_index(POINT_SIZE_DEFAULT_INDEX)
    win._on_key(_Ev("+"))
    win._on_key(_Ev("+"))
    up = win.size_index
    win._on_key(_Ev("-"))
    chk("keyboard + / - step the same control",
        up == POINT_SIZE_DEFAULT_INDEX + 2
        and win.size_index == POINT_SIZE_DEFAULT_INDEX + 1
        and win.canvas.point_size == float(POINT_SIZE_STEPS[up - 1][0]),
        "index after ++- = %d" % win.size_index)
