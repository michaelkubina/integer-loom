"""UI checks: the inspector is one readout and clears the rule bar.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, app, chk = ctx.win, ctx.app, ctx.chk
    cell = ctx.cell
    # --- the inspector is one readout, and it clears the rule bar ----------
    # The rule bar sits along the bottom edge, so an inspector left at the
    # bottom would sit underneath it. It rides in a transparent host lifted
    # above the bar instead. Measure the gap at the narrowest window the layout
    # will take, in cell coordinates, so the check sees the real geometry and
    # not a sliver from an unresolved layout.
    payload = {
        "n": 30030, "fibre": "{2^1, 3^1, 5^1, 7^1, 11^1, 13^1}",
        "K": 1.304, "K_exact": "39373/30171", "M1": 10.3, "M2": 27.5,
        "Omega": 6, "omega": 6, "tags": "square-free",
    }
    win._on_hover(payload)
    app.processEvents()
    win.resize(win.minimumSizeHint().width(), win.height())
    # Two passes: the fibre line re-wraps to a taller block at the narrow width,
    # and the lift host's position settles on the pass after its size grows.
    app.processEvents()
    app.processEvents()
    insp_bottom = win.insp.mapTo(cell, win.insp.rect().bottomRight()).y()
    bar_top = win.rule_bar.mapTo(cell, win.rule_bar.rect().topLeft()).y()
    chk("the inspector clears the rule bar",
        win.insp.parentWidget() is win.insp_holder
        and win.insp_holder.parentWidget() is cell
        and insp_bottom <= bar_top,
        "at %dx%d insp-bottom=%d bar-top=%d (cell %dx%d)"
        % (win.width(), win.height(), insp_bottom, bar_top,
           cell.width(), cell.height()))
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
