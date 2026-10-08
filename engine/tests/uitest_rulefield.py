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
    # "no filter", not "all 15 classes" -- the classes are gone. The claim is the
    # one that matters: an empty field is not a filter, so the whole carrier is
    # selected and the status line says so in those words.
    ck_empty = ("no filter" in neutral
                and str(len(win.engine.n)) in neutral
                and int(win.engine.focus_mask().sum()) == len(win.engine.n)
                and win.engine.focus_expression() is None)
    chk("an empty rule shows no filter and the whole carrier",
        ck_empty, "status=%r" % neutral)

    primes = int(win.engine.evaluate_rule("prime()").sum())
    win.rule_edit.setText("prime()")
    win._apply_rule()
    good = win.rule_status.text()
    chk("a valid rule is echoed with how many points it matched",
        "prime()" in good and ("%d point" % primes) in good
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

    # ---- two searches, one field -----------------------------------------
    # The windows below are the ones that must not lose the last good rule.
    # refresh() is what sets engine.rule_text, and a rejected rule deliberately
    # never reaches refresh(), so the engine keeps the previous text while the
    # field shows the new one. Every other reader of focus_mask() -- the status
    # line, a repaint, an export -- then reads the ENGINE's rule, and it has to
    # be the accepted one. It was not: a rejected rule left the bad text on the
    # engine and the next focus_mask() returned None, which is how an invalid
    # rule could blank the view one repaint later instead of holding steady.
    win.rule_edit.setText("n > 10**40")
    win._apply_rule()
    _good_rows = int(win.engine.focus_mask().sum())
    win.rule_edit.setText("Omega == and and ~~~ nope")
    win._apply_rule()
    engine_kept = win.engine.focus_mask()
    chk("a rejected rule leaves the last good rule on the engine, not just "
        "on screen",
        engine_kept is not None and int(engine_kept.sum()) == _good_rows
        and win.engine.rule_text == "n > 10**40"
        and win.rule_edit.text() == "Omega == and and ~~~ nope",
        "engine-rule=%r field=%r focus=%s"
        % (win.engine.rule_text[:24], win.rule_edit.text()[:24],
           "None" if engine_kept is None else int(engine_kept.sum())))

    # The splitter's complaint is not the evaluator's, and the difference is
    # visible: this rule parses and evaluates perfectly, so without the split
    # check it would be accepted and drawn as one mask where two were asked for.
    win.rule_edit.setText("filter(n > 10) or highlight(n < 100)")
    win._apply_rule()
    or_status = win.rule_status.text()
    or_kept = win.engine.focus_mask()
    chk("a rule that mixes the two searches with `or` says why, and keeps "
        "the last good focus",
        "`or` cannot join" in or_status
        and or_kept is not None and int(or_kept.sum()) == _good_rows,
        "status=%r focus=%s" % (or_status[:46],
                                "None" if or_kept is None else int(or_kept.sum())))

    # Both searches in one field. The masks are compared to what the ENGINE
    # computes for the same text rather than to counts written here: this suite
    # runs on whichever carrier main.py loaded, so a literal would be a claim
    # about a dataset that is not the point.
    win.rule_edit.setText("filter(n % 2 == 0) and highlight(squarefree())")
    win._apply_rule()
    f_rows = win.engine.focus_mask()
    h_rows = win.engine.highlight_mask()
    want_f = win.engine.evaluate_rule("(n % 2 == 0)")
    want_h = win.engine.evaluate_rule("(omega == Omega)")
    chk("one field carries both searches, and they are different masks",
        f_rows is not None and h_rows is not None
        and want_f is not None and want_h is not None
        and int(f_rows.sum()) == int(want_f.sum())
        and int(h_rows.sum()) == int((want_f & want_h).sum())
        and int(h_rows.sum()) < int(f_rows.sum())
        and "invalid" not in win.rule_status.text(),
        "focus=%s/%d highlight=%s/%d status=%r"
        % (int(f_rows.sum()), int(want_f.sum()),
           int(h_rows.sum()), int((want_f & want_h).sum()),
           win.rule_status.text()[:30]))

    # A field holding ONLY a highlight is valid: no filter narrows anything, so
    # the whole carrier stays available and the highlight marks within it. Any
    # check that demanded a filter would refuse this, and the field is exactly
    # where a user starts when they only want to look at something.
    win.rule_edit.setText("highlight(n > 10**40)")
    win._apply_rule()
    only_hl_f = win.engine.focus_mask()
    only_hl_h = win.engine.highlight_mask()
    chk("a field holding only a highlight filters nothing and marks within "
        "the whole carrier",
        only_hl_f is not None
        and int(only_hl_f.sum()) == int(len(win.engine.n))
        and only_hl_h is not None and int(only_hl_h.sum()) == 0
        and "invalid" not in win.rule_status.text(),
        "focus=%d/%d highlight=%s status=%r"
        % (0 if only_hl_f is None else int(only_hl_f.sum()),
           len(win.engine.n),
           "None" if only_hl_h is None else int(only_hl_h.sum()),
           win.rule_status.text()[:26]))

    win.rule_edit.setText("")
    win._apply_rule()
    win._apply_rule()

    # ---- store the current rule as a named filter ------------------------
    # Every write goes to a temp store: this suite must not leave a macro in
    # the shipped one, and a check that did so would be a check that passes by
    # littering.
    import json
    import shutil
    import tempfile
    from app.data import macro_store
    tmp = tempfile.mkdtemp(prefix="uitest-macro-")
    store = tmp + "/macros.json"
    shipped_defaults = dict(win.engine.macros)
    win.engine.save_macros = lambda path=None: macro_store.save(
        win.engine.macros, win.engine.macro_kind, path or store)
    try:
        chk("the bar carries a name field and a store button, in that order",
            win.macro_name_edit.isVisibleTo(win.rule_bar)
            and win.macro_store_btn.isVisibleTo(win.rule_bar)
            and win.rule_bar.layout().indexOf(win.macro_name_edit)
            < win.rule_bar.layout().indexOf(win.macro_store_btn)
            < win.rule_bar.layout().indexOf(win.rule_status),
            "name=%d store=%d"
            % (win.rule_bar.layout().indexOf(win.macro_name_edit),
               win.rule_bar.layout().indexOf(win.macro_store_btn)))

        # The body is written out rather than given as semiprime(): a macro body
        # may not chain, so "semiprime() and n > 100" is a legal RULE and an
        # illegal stored macro. Here the point is that a stored body is usable at
        # once, so the stored form is the arithmetic rather than the call.
        win.rule_edit.setText("Omega == 2 and n > 100")
        win.macro_name_edit.setText("uitest_semiprime_above_100")
        win._on_store_macro()
        # The claim that matters: usable at once, no restart and no reload.
        usable = win.engine.evaluate_rule("uitest_semiprime_above_100()")
        chk("a stored filter is usable immediately, and written to the store",
            usable is not None and int(usable.sum()) > 0
            and win.engine.macro_kind.get("uitest_semiprime_above_100") == "custom"
            and "stored" in win.rule_status.text()
            and any(e["name"] == "uitest_semiprime_above_100"
                    for e in json.loads(open(store, encoding="utf-8")
                                        .read())["macros"]),
            "status=%r kind=%r" % (win.rule_status.text(),
                                   win.engine.macro_kind.get("uitest_semiprime_above_100")))

        # A save must not be able to change an engine macro: it writes the
        # engine's own registry, and for a default that registry is what
        # load() read, the app having no operation that edits one.
        written = {e["name"]: e for e in json.loads(
            open(store, encoding="utf-8").read())["macros"]}
        chk("a save re-states every engine macro unchanged",
            all(written[n]["body"] == b and written[n]["kind"] == "default"
                for n, b in shipped_defaults.items())
            and len(written) == len(shipped_defaults) + 1,
            "written=%d unchanged=%s"
            % (len(written),
               all(written[n]["body"] == b
                   for n, b in shipped_defaults.items())))

        # The four refusals, each of which used to be silent or to succeed.
        # "Refused" means the registry is unchanged -- for an engine macro that
        # is the body, not the name, since the name is of course still there.
        before_bodies = dict(win.engine.macros)
        refused = {}
        for label, name, body in (
                ("an engine macro", "prime", "K == 0 and n > 2"),
                ("a reserved name", "K", "n > 1"),
                ("a body that chains", "uitest_chain", "semiprime() and n > 1"),
                ("a typo", "uitest_typo", "primee() and n > 1")):
            win.rule_edit.setText(body)
            win.macro_name_edit.setText(name)
            win._on_store_macro()
            refused[label] = (dict(win.engine.macros) == before_bodies,
                              win.rule_status.text())
        chk("the bar refuses all four, each with a reason",
            all(unchanged for unchanged, _t in refused.values())
            and all(t for _u, t in refused.values())
            and win.engine.macros.get("prime") == "K == 0",
            "; ".join("%s=unchanged:%s %r" % (k, u, t[:40])
                      for k, (u, t) in refused.items()))

        # Neither refusal may have reached the store either.
        after = {e["name"] for e in json.loads(
            open(store, encoding="utf-8").read())["macros"]}
        chk("a refused store reaches neither the engine nor the file",
            after == set(written) | {"uitest_semiprime_above_100"},
            "in-file=%s" % sorted(after))

        # Deleting the file leaves no macros, rather than half of them: the store is
        # the source, not Python.
        win.engine.remove_macro("uitest_semiprime_above_100")
        missing, _kind, errors = macro_store.load(tmp + "/nothing-here.json")
        chk("a missing store is an empty registry, not an error",
            missing == {} and not errors,
            "macros=%d errors=%s" % (len(missing), errors or "none"))
        _again, _kinds, _e = macro_store.load(store)
        chk("the engine's own come back from the store, not from the code",
            len([n for n, k in _kinds.items() if k == "default"])
            == len(shipped_defaults)
            and all(_again[n] == b for n, b in shipped_defaults.items()),
            "defaults=%d of %d"
            % (len([n for n, k in _kinds.items() if k == "default"]),
               len(shipped_defaults)))
    finally:
        win.engine.macros = dict(shipped_defaults)
        win.engine.macro_kind = {k: "default" for k in shipped_defaults}
        win.engine._bump_rule_epoch()
        shutil.rmtree(tmp, ignore_errors=True)
