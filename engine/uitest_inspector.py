"""UI checks: the inspector is one readout and is not under the rule bar.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    # --- the inspector is one readout, and it is not under the rule bar ----
    # The collision depends entirely on the inspector's width, so the content
    # has to be set first. The frame is max 320px, but against the short prompt
    # it sits at 137px and never reaches the rule bar; a long fibre does, because
    # "fibre F(n) = {2^1, 3^1, ...}" has no spaces to wrap at, so its size hint
    # is the whole string and the frame clamps to the 320 maximum. That is most
    # composites, so this is the common case and not an edge case: measured, the
    # inspector is 316x103 and overlaps a 620px rule bar by 125px at 1024 wide,
    # and by 178px at the window's 893px minimum. Probe the narrowest width the
    # window will take, and require a substantial overlap so the check cannot
    # pass on a sliver or on an unresolved layout.
    payload = {
        "n": 30030, "fibre": "{2^1, 3^1, 5^1, 7^1, 11^1, 13^1}",
        "K": 1.304, "K_exact": "39373/30171", "M1": 10.3, "M2": 27.5,
        "Omega": 6, "omega": 6, "tags": "square-free",
    }
    win._on_hover(payload)
    app.processEvents()
    win.resize(win.minimumSizeHint().width(), win.height())
    app.processEvents()
    sib = win.insp.parentWidget().children()
    idx = {w: i for i, w in enumerate(sib)}
    overlap_px = (win.insp.geometry()
                  .intersected(win.rule_bar.geometry()).width())
    insp_on_top = (win.insp in idx and win.rule_bar in idx
                   and idx[win.insp] > idx[win.rule_bar])
    chk("the inspector sits above the rule bar where they overlap",
        overlap_px > 50 and insp_on_top,
        "at %dx%d (insp %dx%d, rule_bar %dx%d) overlap=%dpx  child-order "
        "insp=%s rule_bar=%s"
        % (win.width(), win.height(),
           win.insp.width(), win.insp.height(),
           win.rule_bar.width(), win.rule_bar.height(), overlap_px,
           idx.get(win.insp), idx.get(win.rule_bar)))
    win.resize(1600, win.height())
    app.processEvents()

    # The payload keys the renderer needs, so a rename cannot leave the
    # inspector raising KeyError mid-hover.
    rendered = win.insp_label.text().splitlines()
    factors_once = (rendered[1].count("2^1") == 1
                    and "2^1*3^1*5^1*7^1*11^1*13^1" not in win.insp_label.text())
    chk("the inspector renders one layout, factors exactly once",
        len(rendered) == 7
        and rendered[0].startswith("n = ")
        and rendered[1].startswith("fibre F(n) = ")
        and rendered[2].startswith("K(n) = ")
        and rendered[3].startswith("M1 = ln n = ")
        and rendered[4].startswith("M2 = ")
        and rendered[5].startswith("Omega = ")
        and rendered[6].startswith("tags: ")
        and factors_once,
        "lines=%d %s" % (len(rendered), rendered))
    win._on_hover(None)
    chk("the inspector falls back to its prompt when nothing is hovered",
        win.insp_label.text() == "Move cursor over a point.",
        "text=%r" % win.insp_label.text())
