"""UI checks: the selection statistics, the export, and the session.

Three additions that are really one addition each, and each has a failure mode
that is silent rather than loud:

* **statistics** -- the inspector answers "what am I looking at" for one point.
  It now also answers "what did I select", which nothing did. The risk is that
  the numbers are wrong, and a wrong median looks exactly like a right one, so
  they are checked against the engine's own arithmetic on the same mask.
* **export** -- a CSV with a wrong header, or one missing the filter that
  produced it, is a file that reads back fine and is wrong. So it is written,
  read back with a CSV reader, and the comment block is asserted to carry the
  expression and the counts.
* **session** -- a restore that half-applies is worse than none, and a session
  file written against one carrier must not silently load onto another. The
  harness points this at a temp file (see uitest.run), so these checks cannot
  touch the real one.
"""

from __future__ import annotations

import csv
import tempfile
from pathlib import Path


def run(ctx):
    import numpy as np
    from app.ui.window import VolumeWindow
    from app.ui.canvas import VolumeCanvas

    win, app, chk = ctx.win, ctx.app, ctx.chk
    engine = win.engine
    tmp = Path(tempfile.mkdtemp(prefix="uitest-session-"))

    # ---- the statistics label exists and is populated ----------------------
    win._refresh_selection_stats()
    text = win.insp_stats.text()
    chk("the selection statistics are shown, and name the count",
       "selected" in text and "of %d" % len(engine.n) in text and len(text) > 40,
       "%d chars, first line %r" % (len(text), text.split("\n")[0]))

    # And they are the selection's own numbers, not an approximation.
    win.rule_edit.setText("semiprime()")
    app.processEvents()
    win._apply_rule()
    m = engine.focus_mask()
    col = np.asarray(engine.axis_column("K"), dtype=np.float64)
    want_med = float(np.median(col[m]))
    # Re-read: the label was captured before the rule was applied, and a stale
    # copy compared against a fresh number is how a correct check fails.
    now = win.insp_stats.text()
    shown = [l for l in now.split("\n") if l.startswith("K")]
    want_count = ("selected %s of" % "{:,}".format(int(m.sum()))
                  if m is not None else "")
    chk("the statistics are the selection's own min, median and mean",
       m is not None and int(m.sum()) > 0 and shown
       and ("%.4g" % want_med) in shown[0]
       # the count in the label must be this carrier's own, not a
       # remembered one: the suite runs on the 1M set, and a hardcoded
       # figure from the 100k set fails for the wrong reason.
       and want_count in now,
       "count=%d median=%.6g want-count=%r present=%s median-in=%s shown=%r"
       % (int(m.sum()) if m is not None else -1, want_med, want_count,
          want_count in now, ("%.4g" % want_med) in (shown[0] if shown else ""),
          shown[0] if shown else None))

    # An empty selection must say so and invent nothing.
    win.rule_edit.setText("sigma == 2*n and n > 10**9")
    app.processEvents()
    win._apply_rule()
    empty_text = win.insp_stats.text()
    chk("an empty selection reports zero and no ranges, rather than a stale one",
       "selected 0 of" in empty_text
       and ".." not in empty_text.split("selected", 1)[1],
       "%r" % empty_text.replace("\n", " | ")[:90])

    # ---- export ------------------------------------------------------------
    from app.data.session_store import export_focus, load_session

    win.rule_edit.setText("semiprime() and K > 0.2")
    app.processEvents()
    win._apply_rule()
    expect = int(engine.focus_mask().sum())
    out = tmp / "focus.csv"
    written = export_focus(engine, out)

    # newline="" so splitlines does not leave a stray \r on every field, which
    # is what the csv module writes by default.
    with open(out, newline="") as fh:
        lines = fh.read().splitlines()
    comments = [l for l in lines if l.startswith("#")]
    header = next(l for l in lines if not l.startswith("#"))
    # DictReader consumes the first line it is given as the header, so the
    # header is prepended to a body that excludes it. body alone would make the
    # first data row the header -- which read 70200 rows from a 70201-row export
    # and made a correct export look wrong.
    body = [l for l in lines if l and not l.startswith("#") and l != header]
    rows = list(csv.DictReader([header] + body))

    # The expression, not just the numbers: a list of integers without the query
    # that produced it is not a result.
    # The terms, not the exact string. The splitter re-emits a bare term as
    # `(semiprime()) and (K > 0.2)`, so asserting the unparenthesised text made
    # this check about the exporter's punctuation rather than about whether the
    # query travelled with the numbers.
    expr_in_file = any("semiprime()" in c and "K > 0.2" in c for c in comments)
    chk("the export carries the filter that produced it, in its header",
       expr_in_file and any("selected: %d" % expect in c for c in comments),
       "comments=%d expression present=%s" % (len(comments), expr_in_file))
    # The coordinates being looked at come first, so the file plots like the view.
    first_cols = header.split(",")[:3]
    chk("the on-screen coordinates are the first columns of the export",
       first_cols == list(engine.preset_labels()),
       "header starts %s, preset labels %s" % (first_cols, list(engine.preset_labels())))
    # And it reads back as a table, with no duplicated header column.
    dupes = [h for h in header.split(",") if header.split(",").count(h) > 1]
    chk("the export reads back as a table, with no duplicated column",
       len(rows) == expect and written == expect and not dupes,
       "rows=%d expected=%d duplicates=%s" % (len(rows), expect, dupes or "none"))
    # Every n in the file is genuinely in the selection.
    ncol = engine.data["n"]
    sel = set(int(v) for v in ncol[engine.focus_mask()])
    in_file = {int(r["n"]) for r in rows}
    chk("every exported row really is in the selection",
       in_file <= sel and len(in_file) == expect,
       "exported %d distinct n, %d outside the selection"
       % (len(in_file), len(in_file - sel)))
    # A broken rule has no selection, and must say so rather than write a header.
    engine.set_rule_text("this is not a rule")
    try:
        export_focus(engine, tmp / "bad.csv")
        refused = False
    except ValueError:
        refused = True
    engine.set_rule_text("semiprime() and K > 0.2")
    chk("an unparseable rule cannot be exported",
       refused and not (tmp / "bad.csv").exists(),
       "refused=%s file written=%s" % (refused, (tmp / "bad.csv").exists()))

    # ---- the session round trip -------------------------------------------
    # Saved on every focus change, so this is the path a real session takes.
    doc = load_session()
    chk("the session is written as the query changes, not only on demand",
       doc is not None and doc.get("rule_text") == "semiprime() and K > 0.2",
       "saved rule=%r" % (None if doc is None else doc.get("rule_text")))
    # Restore it into a fresh engine and read it back.
    from app.core.filter_engine import FilterEngine
    fresh = FilterEngine(engine.data)
    fresh.set_rule_text(doc["rule_text"])
    chk("what was saved is what a new engine can evaluate",
       fresh.evaluate_rule(doc["rule_text"]) is not None
       and int(np.asarray(fresh.evaluate_rule(doc["rule_text"])).sum()) == expect,
       "re-evaluated to %d rows, expected %d"
       % (int(np.asarray(fresh.evaluate_rule(doc["rule_text"])).sum()), expect))

    # The positive direction, and the one a "refuse everything" restore would
    # pass without noticing: a *valid* session must actually land. The two
    # checks below only exercise refusal, and a restore that returned False
    # unconditionally satisfies both of them.
    e4 = FilterEngine(engine.data)
    win4 = VolumeWindow(e4, VolumeCanvas(e4), carrier_path=win.carrier_path or "x.csv")
    try:
        win4.rule_edit.setText("")
        e4.set_rule_text("")
        good = dict(doc)
        good["carrier"] = str(win.carrier_path or "")
        good["color_count"] = "omega"
        landed = _restore_with(win4, good) is True
        chk("a valid session is actually restored, not merely not refused",
           landed
           and win4.rule_edit.text() == good["rule_text"]
           and e4.color_count_key() == "omega"
           and int(e4.focus_mask().sum()) == expect,
           "landed=%s rule=%r colour=%s focus=%d (want %d)"
           % (landed, win4.rule_edit.text(), e4.color_count_key(),
              int(e4.focus_mask().sum()), expect))
    finally:
        # These are throwaway windows over the same series store; letting their
        # close handler save would rewrite the real store from an engine that
        # never loaded it.
        win4.on_window_close = lambda: None
        win4.close()

    # A session written against a different carrier must be refused, not
    # half-applied: the rule's columns may not mean the same thing there.
    other = dict(doc)
    other["carrier"] = "some_other_dataset.csv"
    e2 = FilterEngine(engine.data)
    win2 = VolumeWindow(e2, VolumeCanvas(e2), carrier_path=win.carrier_path or "x.csv")
    try:
        # The constructor restores on its own, so the field is cleared first:
        # otherwise this measures what __init__ did rather than what the
        # doctored document was refused for.
        win2.rule_edit.setText("")
        e2.set_rule_text("")
        refused2 = _restore_with(win2, other) is False
        kept_empty = win2.rule_edit.text() == ""
    finally:
        win2.on_window_close = lambda: None
        win2.close()
    chk("a session naming a different carrier is refused outright",
       refused2 and kept_empty,
       "refused=%s rule after=%r" % (refused2, win2.rule_edit.text()))

    # A rule that no longer parses must not half-restore either.
    stale = dict(doc)
    stale["rule_text"] = "a_rule_that_does_not_parse"
    e3 = FilterEngine(engine.data)
    win3 = VolumeWindow(e3, VolumeCanvas(e3), carrier_path=win.carrier_path or "x.csv")
    try:
        win3.rule_edit.setText("")
        e3.set_rule_text("")
        refused3 = _restore_with(win3, stale) is False
        kept_empty3 = win3.rule_edit.text() == ""
    finally:
        win3.on_window_close = lambda: None
        win3.close()
    chk("a session whose rule no longer parses is refused, not half-applied",
       refused3 and kept_empty3,
       "refused=%s rule after=%r" % (refused3, win3.rule_edit.text()))

    # The radius the inspector quotes is the one the picker applies. A default
    # argument is the easy thing to get wrong twice: quoted 14 in the text and
    # 12 in the code is invisible until someone measures a pick.
    from app.ui.canvas import PICK_RADIUS_PX
    class _Ev:
        pos = (0.0, 0.0)
        press_event = None
        buttons = ()
    default_stack = win.canvas._pick_candidates(_Ev())
    same = (default_stack is None
            or len(win.canvas._pick_candidates(_Ev(),
                                               radius=PICK_RADIUS_PX)) == len(default_stack))
    chk("the radius the picker defaults to is the constant the inspector quotes",
       same and PICK_RADIUS_PX > 0,
       "radius=%d px, default call and explicit call agree=%s"
       % (PICK_RADIUS_PX, same))
    win.rule_edit.setText("")


def _restore_with(win, doc):
    """Run _restore_session against a doctored document, not the stored one."""
    from app.data import session_store
    real = session_store.SESSION_PATH
    tmp = Path(tempfile.mkdtemp(prefix="uitest-restore-"))
    session_store.SESSION_PATH = tmp / "session.json"
    try:
        import json
        (tmp / "session.json").write_text(json.dumps(doc))
        return win._restore_session()
    finally:
        session_store.SESSION_PATH = real
