"""UI checks: the rule field: bottom-centre, and that it reports what it did.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    win, chk = ctx.win, ctx.chk
    cell = ctx.cell
    # --- the rule field: bottom-centre, and it must report what it did -----
    chk("rule bar is a bottom-centre overlay",
        win.rule_bar.objectName() == "ruleBar"
        and win.rule_bar.parentWidget() is cell,
        "parent=%s" % (win.rule_bar.parentWidget().objectName() or "-"))
    rb = win.rule_bar.geometry()
    chk("rule bar hugs the bottom and is horizontally centred",
        abs((rb.left() + rb.right()) / 2 - cell.width() / 2) <= 2
        and abs(rb.bottom() - cell.height()) <= 2,
        "rule=%s cell=%dx%d" % (rb, cell.width(), cell.height()))
    chk("the rule field is wide enough to read a rule",
        win.rule_edit.width() >= 400, "edit_w=%d" % win.rule_edit.width())

    # The status line is no longer just a count: it publishes the composed query
    # and the count. That is the point of the refactor -- a filter built from six
    # controls has to be readable in one place -- so these checks are about the
    # status *describing the filter that is on screen*, and about it surviving
    # all three outcomes: cleared, matched, and unparseable.
    win.rule_edit.setText("")
    win._apply_rule()
    neutral = win.rule_status.text()
    ck_empty = ("all 15 classes" in neutral
                and str(len(win.engine.n)) in neutral
                and win.engine.focus_mask().sum() == len(win.engine.n))
    chk("an empty rule shows the neutral filter and the whole carrier",
        ck_empty, "status=%r" % neutral)

    primes = int(win.engine.evaluate_rule("is_prime").sum())
    win.rule_edit.setText("is_prime")
    win._apply_rule()
    good = win.rule_status.text()
    chk("a valid rule is echoed with how many points it matched",
        "is_prime" in good and ("%d point" % primes) in good
        and int(win.engine.focus_mask().sum()) == primes,
        "status=%r expected %d points" % (good, primes))

    win.rule_edit.setText("Omega == and and ~~~ nope")
    win._apply_rule()
    chk("an unparseable rule says so and keeps the last good focus",
        win.rule_status.text() == "invalid rule"
        and int(win.engine.focus_mask().sum()) == primes,
        "status=%r focus=%d"
        % (win.rule_status.text(), int(win.engine.focus_mask().sum())))

    win.rule_edit.setText("n > 10**40")
    win._apply_rule()
    chk("a valid rule that matches nothing reports zero",
        "0 points" in win.rule_status.text()
        and int(win.engine.focus_mask().sum()) == 0,
        "status=%r" % win.rule_status.text())
    win.rule_edit.setText("")
    win._apply_rule()
    win._apply_rule()
