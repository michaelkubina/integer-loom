"""UI checks: the rule field: a fixed field on a centred bottom bar.

Sliced out of _ui_checks in main.py, which was one 1,285-line function
holding every concern in the engine. Each module gets the window, the app and a
check callback from uitest.Ctx; the assertions are unchanged.
"""


def run(ctx):
    from PySide6.QtCore import Qt

    win, app, chk = ctx.win, ctx.app, ctx.chk
    cell = ctx.cell
    # --- the rule field: a centred bar, and it must report what it did -----
    chk("the rule bar is a centred overlay that fits what it holds",
        win.rule_bar.objectName() == "ruleBar"
        and win.rule_bar.parentWidget() is cell
        and win.rule_bar.minimumWidth() != win.rule_bar.maximumWidth()
        and win.rule_bar.width() <= win.rule_bar.sizeHint().width() + 2,
        "parent=%s width=%d sizeHint=%d" % (
            win.rule_bar.parentWidget().objectName() or "-",
            win.rule_bar.width(), win.rule_bar.sizeHint().width()))
    # The corners have to actually be rounded, and the only way to see that is
    # the pixels: a rounded corner shows the window behind it, a square one
    # shows the border. The radius also has to stay under half the bar's height
    # -- at or above it Qt draws the border square, which is how this bar lost
    # its corners while the action bar kept its own.
    from app.ui import theme
    c = theme.chrome_colors(theme.active_theme())
    _gap = theme.UI_GAP
    border_hex = c.get("border", "#333e52")
    want = int(border_hex[1:3], 16) << 16 | int(border_hex[3:5], 16) << 8 \
        | int(border_hex[5:7], 16)
    tl = win.rule_bar.mapTo(win, win.rule_bar.rect().topLeft())
    corner = win.grab().toImage().pixel(tl.x(), tl.y())
    chk("the rule bar's corners are rounded, not square",
        corner != want,
        "corner=%08x border=%08x" % (corner, want))
    # The export button used to size itself to its text and come out a button
    # and a half short, and the strip gave its buttons less air than the action
    # bar above it.
    chk("the export button matches the pickers, and the strip pads them",
        win.rule_export_btn.height() == win._popovers[0]._trigger.height()
        and win.rule_bar.height() - win.rule_export_btn.height() >= 8,
        "export_h=%d picker_h=%d bar_h=%d"
        % (win.rule_export_btn.height(), win._popovers[0]._trigger.height(),
           win.rule_bar.height()))
    rb = win.rule_bar.geometry()
    chk("the rule bar is wider than the old 900px but not full width, and "
        "hugs the bottom centre",
        abs((rb.left() + rb.right()) / 2 - cell.width() / 2) <= 2
        and abs(rb.bottom() - cell.height()) <= 2
        and 900 < rb.width() < cell.width() - 2,
        "rule=%s cell=%dx%d" % (rb, cell.width(), cell.height()))
    chk("the rule field is a fixed width, wide enough to read a rule",
        win.rule_edit.minimumWidth() == win.rule_edit.maximumWidth()
        and win.rule_edit.width() >= 400,
        "fixed=%s w=%d"
        % (win.rule_edit.minimumWidth() == win.rule_edit.maximumWidth(),
           win.rule_edit.width()))

    # The status line publishes only the generated half of the query (the named
    # series layers); the free-text rule is already in the field and is not
    # echoed. The counts live in their own corner box. These checks are about
    # the two readouts *describing the filter that is on screen*, and about them
    # surviving all three outcomes: cleared, matched, and unparseable.
    win.rule_edit.setText("")
    win._apply_rule()
    neutral = win.rule_status.text()
    counts = win.focus_count_label.text()
    # An empty field is not a filter, so the whole carrier is selected and all
    # three counts equal it. The status line is blank: no rule to echo and no
    # series layer to name.
    ck_empty = (neutral == ""
                and "carrier: {:,}".format(len(win.engine.n)) in counts
                and "filtered: {:,}".format(len(win.engine.n)) in counts
                and "highlighted: 0" in counts
                and int(win.engine.focus_mask().sum()) == len(win.engine.n)
                and win.engine.focus_expression() is None)
    chk("an empty rule shows no filter and the whole carrier",
        ck_empty, "status=%r counts=%r" % (neutral, counts))

    primes = int(win.engine.evaluate_rule("prime()").sum())
    win.rule_edit.setText("prime()")
    win._apply_rule()
    good = win.rule_status.text()
    counts = win.focus_count_label.text()
    chk("a typed rule is not echoed, and the counts say what it matched",
        "prime()" not in good
        and "filtered: {:,}".format(primes) in counts
        and int(win.engine.focus_mask().sum()) == primes,
        "status=%r counts=%r expected %d filtered" % (good, counts, primes))
    # The counts are their own framed box in the window's lower-right corner, not
    # part of the bar: the bar is centred and narrow enough that an in-bar count
    # would sit mid-window, and a box is how every other readout here is drawn.
    ch = win.count_holder.geometry()
    fg = win.focus_count.geometry()
    chk("the counts are their own box at the lower-right corner",
        win.rule_bar.layout().indexOf(win.focus_count) == -1
        and win.count_holder.parentWidget() is cell
        and win.focus_count.objectName() == "focusCount"
        and abs(ch.right() - cell.width()) <= 2
        and abs(ch.bottom() - cell.height()) <= 2
        and abs(fg.right() - (win.count_holder.width() - _gap)) <= 2
        and abs(fg.bottom() - (win.count_holder.height() - _gap)) <= 2,
        "holder=%s box=%s cell=%dx%d in-bar=%s"
        % (ch, fg, cell.width(), cell.height(),
           win.rule_bar.layout().indexOf(win.focus_count)))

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
        "filtered: 0" in win.focus_count_label.text()
        and int(win.engine.focus_mask().sum()) == 0,
        "counts=%r" % win.focus_count_label.text())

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

        # The insert combo: a click-based way to write name() into the field,
        # beside the store button, listing exactly the live registry.
        combo_items = [win.macro_insert_combo.itemData(i)
                       for i in range(win.macro_insert_combo.count())]
        chk("an insert combo sits beside the store button, listing the registry",
            win.macro_insert_combo.isVisibleTo(win.rule_bar)
            and win.rule_bar.layout().indexOf(win.macro_store_btn)
            < win.rule_bar.layout().indexOf(win.macro_insert_combo)
            and combo_items == [None] + win.engine.macro_names(),
            "items=%d" % win.macro_insert_combo.count())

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

        # A name stored a moment ago is pickable at once, and picking writes
        # name() at the cursor and snaps the combo back to its placeholder.
        win.rule_edit.setText("n > 100 and ")
        win.rule_edit.setCursorPosition(len(win.rule_edit.text()))
        i = win.macro_insert_combo.findData("uitest_semiprime_above_100")
        win.macro_insert_combo.setCurrentIndex(i)
        win.macro_insert_combo.activated.emit(i)
        chk("a stored macro is pickable, and picking inserts name() at the cursor",
            i >= 0
            and win.rule_edit.text() == "n > 100 and uitest_semiprime_above_100()"
            and win.macro_insert_combo.currentIndex() == 0,
            "index=%d text=%r combo=%d"
            % (i, win.rule_edit.text(), win.macro_insert_combo.currentIndex()))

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

        # ---- the macros menu, the same registry read from the bar ----------
        # Opened through its trigger, because the rows are rebuilt per open: a
        # menu shown without opening would be checked against whatever it last
        # held.
        menu = win._macros_pop
        menu._trigger.click()
        app.processEvents()
        rows = win._mac_rows
        chk("the macros menu lists exactly what the engine holds",
            menu.isVisible()
            and set(rows) == set(win.engine.macro_names())
            and "prime" in rows and "uitest_semiprime_above_100" in rows,
            "rows=%s" % sorted(rows))
        # An engine macro is protected by the engine, so offering edit and
        # remove on it would promise two operations that both come back refused.
        chk("an engine macro carries no edit and no remove, a custom one both",
            rows["prime"]["edit"] is None and rows["prime"]["rm"] is None
            and rows["uitest_semiprime_above_100"]["edit"] is not None
            and rows["uitest_semiprime_above_100"]["rm"] is not None,
            "prime edit=%s custom edit=%s"
            % (rows["prime"]["edit"],
               rows["uitest_semiprime_above_100"]["edit"]))

        rows["uitest_semiprime_above_100"]["edit"].click()
        app.processEvents()
        chk("editing a custom macro loads its name and its body into the bar",
            not menu.isVisible()
            and win.macro_name_edit.text() == "uitest_semiprime_above_100"
            and win.rule_edit.text() == "Omega == 2 and n > 100"
            and "editing" in win.rule_status.text(),
            "name=%r rule=%r status=%r"
            % (win.macro_name_edit.text(), win.rule_edit.text(),
               win.rule_status.text()))

        menu._trigger.click()
        app.processEvents()
        from PySide6.QtWidgets import QMessageBox
        real_q = QMessageBox.question
        QMessageBox.question = staticmethod(lambda *_a, **_k: QMessageBox.Yes)
        try:
            win._mac_rows["uitest_semiprime_above_100"]["rm"].click()
            app.processEvents()
        finally:
            QMessageBox.question = real_q
        on_disk = {e["name"] for e in json.loads(
            open(store, encoding="utf-8").read())["macros"]}
        chk("removing a custom macro reaches the engine, the menu and the file",
            "uitest_semiprime_above_100" not in win.engine.macro_names()
            and "uitest_semiprime_above_100" not in win._mac_rows
            and "uitest_semiprime_above_100" not in on_disk
            and "removed" in win.rule_status.text(),
            "engine=%d menu=%d file=%s status=%r"
            % (len(win.engine.macro_names()), len(win._mac_rows),
               "uitest_semiprime_above_100" in on_disk,
               win.rule_status.text()))
        chk("removing a macro also drops it from the insert combo",
            win.macro_insert_combo.findData("uitest_semiprime_above_100") < 0,
            "items=%d" % win.macro_insert_combo.count())
        win._close_popover()
        app.processEvents()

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
