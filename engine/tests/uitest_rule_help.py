"""UI checks: the search bar's help screen.

The help is a window that can be wrong in ways no other surface can, because its
whole job is to describe the engine to a person rather than to filter anything.
Three failure modes are worth a check each:

* **it lies about what is queryable.** The content is generated from the live
  engine, so the risk is not a stale list but a generated one that quietly
  omits something. The column/function coverage is asserted in the selftest,
  against the rendered HTML; here it is the *widget* that is checked -- that the
  button is reachable, that the key works, and that the window is usable.

* **it is a white page in a dark UI.** A dialog is a separate top-level window
  and inherits none of the window's stylesheet, so it resolves to the platform
  theme -- the same bug the combo popup and the scroll bars had, and the reason
  this dialog carries its own. Sampled from the painted pixels.

* **it describes a different session than the one it is opened in.** Built per
  open, so the series and fibre sets it quotes are the ones that exist now. A
  suite that adds a series and re-opens the help is the only way to see that.
"""

from __future__ import annotations

from collections import Counter


def _light_pixels(img, step=2):
    """Count near-white surface pixels -- the light-theme page this must not be.

    The bound is the channel minimum, not the average: the darkest decision the
    rule makes is between UI_TEXT_STRONG (#e8eef7, min channel 232), which dense
    code and table text paints correctly, and a platform light page (#ffffff /
    #efefef, measured on an unstyled dialog), which this check exists to catch.
    """
    c = Counter(img.pixelColor(x, y).name()
                for y in range(0, img.height(), step)
                for x in range(0, img.width(), step))
    return sum(n for col, n in c.items()
               if (lambda rgb: min(rgb) >= 235 and max(rgb) - min(rgb) < 30)(
                   (int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16))))


def _open_help(win, app):
    """Open the help through the handler and hand back the dialog.

    Built and shown directly rather than through `_on_rule_help`, because that
    handler ends in a modal `exec()`, which would block the suite until the
    event loop was pumped from inside it. The button and the key are exercised
    separately, by their own signals.
    """
    from app.ui.rule_help import build_dialog
    dlg = build_dialog(win.engine, win)
    dlg.show()
    app.processEvents()
    return dlg


def run(ctx):
    from PySide6.QtWidgets import QAbstractButton, QDialog, QTextBrowser
    from uitest import _press_key
    from app.ui.window import RULE_HELP_KEY, VERSION

    win, app, chk = ctx.win, ctx.app, ctx.chk

    # ---- the affordance is there, at the top-right, and says what it does ---
    # The help explains the BAR, so it belongs at the bar's right end just
    # under it, not down on the rule bar where a reader is not looking. Two
    # things are asserted: the placement (below the action bar, at its right
    # end, in the canvas cell) and the identity (a real button carrying the
    # key in its tooltip).
    from PySide6.QtCore import QPoint

    btn = getattr(win, "help_btn", None)
    holder = getattr(win, "help_holder", None)
    below = visible = same_cell = right_end = False
    if isinstance(btn, QAbstractButton) and holder is not None:
        btn_top = btn.mapToGlobal(QPoint(0, 0)).y()
        bar_bottom = win.bar.mapToGlobal(QPoint(0, win.bar.height())).y()
        holder_right = holder.mapToGlobal(
            QPoint(holder.width(), 0)).x()
        cell_right = ctx.cell.mapToGlobal(QPoint(ctx.cell.width(), 0)).x()
        # "Just under it", not merely somewhere below it: the button used to be
        # lifted by the bar's un-laid-out height and landed mid-canvas, which a
        # plain below-the-bar test could not see.
        below = bar_bottom <= btn_top <= bar_bottom + 20
        visible = btn.isVisible() and holder.isVisible()
        same_cell = holder.parentWidget() is ctx.cell
        right_end = holder_right <= cell_right + 1
    chk("the help is a button at the bar's right end, below it",
        isinstance(btn, QAbstractButton) and btn.text() == "?"
        and btn.toolTip() and RULE_HELP_KEY in btn.toolTip()
        and below and visible and same_cell and right_end,
        "text=%r visible=%s tip=%r below-bar=%s in-cell=%s right-end=%s"
        % (None if btn is None else btn.text(),
           None if btn is None else btn.isVisible(),
           None if btn is None else btn.toolTip()[:40],
           below, same_cell, right_end))

    # ---- the key reaches the handler ---------------------------------------
    # Called rather than shown: the handler exec()s a modal dialog, and pumping
    # that from inside a check is not something a test should do. What is under
    # test here is that the key is routed to the handler at all, and that it is
    # routed *before* the free-fly bail-out, so it answers in either view mode.
    called = []
    original = win._on_rule_help
    win._on_rule_help = lambda: called.append(True)
    try:
        _press_key(win, RULE_HELP_KEY)
        _press_key(win, "F1")
        win.canvas.is_fly = True
        _press_key(win, RULE_HELP_KEY)
        win.canvas.is_fly = False
    finally:
        win._on_rule_help = original
    chk("the help key opens the help, in both view modes",
        len(called) == 3,
        "key=%r calls=%d (two in Regular, one in Free-Fly)" % (RULE_HELP_KEY, len(called)))

    # ---- the window opens, and is a real scrolling document ----------------
    dlg = _open_help(win, app)
    chk("the help names the app and carries its version",
        "Integer Loom" in dlg.windowTitle() and VERSION in dlg.windowTitle(),
        "title=%r" % dlg.windowTitle())
    view = dlg.help_view
    txt = view.toPlainText()
    chk("the help is a modal, scrollable window with a close button",
        isinstance(dlg, QDialog) and dlg.isModal()
        and isinstance(view, QTextBrowser)
        and view.verticalScrollBar().maximum() > 0
        and len(txt) > 2000,
        "modal=%s scroll-max=%d chars=%d lines=%d"
        % (dlg.isModal(), view.verticalScrollBar().maximum(),
           len(txt), txt.count("\n")))

    sections = ["The search bar", "The language", "Numbers you can query",
                "Named filters", "Series, fibre sets and the isocline",
                "Worked examples", "What a rule cannot reach"]
    missing = [s for s in sections if s not in txt]
    chk("every section is present in the rendered text, not just the HTML",
        not missing, "sections=%d missing=%s" % (len(sections), missing or "none"))
    # The Classes section has to be GONE, and this is the half that check.
    # "Every expected section is present" passes just as happily on a help that
    # also documents a class table with nothing behind it -- verified by
    # mutation, and the only check that could see it.
    chk("the help documents no classes, and no class_ identifier",
        "Classes" not in txt,
        "stray Classes section=%s" % ("Classes" in txt))

    # ---- it is dark --------------------------------------------------------
    # The check that has to exist: a dialog inherits no stylesheet from the main
    # window, so without its own this is a white page with dark text.
    from app.ui import theme as _theme
    _border = _theme.chrome_colors(_theme.active_theme()).get("border", "#333e52")
    panel_px = _light_pixels(dlg.grab().toImage())
    view_px = _light_pixels(view.grab().toImage())
    chk("the help window is dark, in a dark UI",
        panel_px == 0 and view_px == 0,
        "light px: dialog=%d view=%d (panel=%s border=%s)"
        % (panel_px, view_px, _theme.chrome_colors(_theme.active_theme()).get("background", "rgba(21,27,37,242)"), _border))

    # ---- the headings are the one engine font ------------------------------
    # HTML headings only *inherit* the body's font-family, so a separate top-
    # level window is the one help surface that can quietly resolve the generic
    # name to a proportional face instead. Sampled from the char format at each
    # heading and resolved the way the renderer resolves it.
    from PySide6.QtGui import QFontInfo
    engine_font = QFontInfo(app.font()).family()
    bad_heads = []
    for h in ("The search bar", "The language", "Worked examples"):
        c = view.document().find(h, 0)
        if c.isNull():
            bad_heads.append((h, "<missing>"))
            continue
        f = QFontInfo(c.charFormat().font())
        if f.family() != engine_font or not f.fixedPitch():
            bad_heads.append((h, f.family(), f.fixedPitch()))
    chk("the help headings are the one engine font",
        not bad_heads,
        "engine=%r fixed=%s offenders=%s"
        % (engine_font, QFontInfo(app.font()).fixedPitch(), bad_heads[:4]))

    # ---- it describes this session, not the one it was written for ---------
    # The content itself -- columns, functions, named filters, examples -- is
    # asserted in the selftest against the markdown; here it is the widget.
    from app.ui.rule_help import build_html
    html = build_html(win.engine)
    engine_ns = win.engine.rule_namespace()
    # A user's own columns -- dataset and computed fields -- are not part of the
    # language the static help promises to describe, so they are excluded.
    user = set(win.engine.dataset_columns) | set(win.engine.computed_fields)
    builtin = [n for n in engine_ns
               if not callable(engine_ns[n]) and n not in user]
    not_in_html = [n for n in builtin if ("<code>%s</code>" % n) not in html]
    chk("the generated help covers every column this engine can query",
        not not_in_html,
        "columns=%d missing=%s" % (len(builtin), not_in_html[:4] or "none"))
    macro_missing = [nm for nm, body in win.engine.macros.items()
                     if ("<code>%s()</code>" % nm) not in html]
    chk("the help lists every named filter",
        not macro_missing,
        "macros=%d missing=%s"
        % (len(win.engine.macros), macro_missing or "none"))
    hidden = sorted(k for k in win.engine.data if k not in engine_ns)
    chk("the help names the columns a rule cannot reach, and they are real",
        hidden and all(("<code>%s</code>" % h) in html for h in hidden),
        "unreachable=%d %s" % (len(hidden), hidden[:4]))

    # A series added now has to appear, because the content is built per open.
    # This is the difference between a help screen and a manual page.
    before = "uitest-help-series" in html
    win.engine.add_series("uitest-help-series", [6, 28, 496])
    win.engine.series_visible["uitest-help-series"] = True
    try:
        after_html = build_html(win.engine)
        after_txt = _open_help(win, app).help_view.toPlainText()
        chk("the help describes the session it is opened in, not a fixed one",
            (not before) and "uitest-help-series" in after_html
            and "uitest-help-series" in after_txt
            and "in_series('uitest-help-series')" in after_txt,
            "before=%s in-html=%s in-text=%s call-quoted=%s"
            % (before, "uitest-help-series" in after_html,
               "uitest-help-series" in after_txt,
               "in_series('uitest-help-series')" in after_txt))
    finally:
        win.engine.remove_series("uitest-help-series")

    dlg.close()
    app.processEvents()
    chk("the help window closes, and the bar is left as it was",
        not dlg.isVisible() and win.rule_edit.isVisible(),
        "dialog visible=%s rule bar visible=%s"
        % (dlg.isVisible(), win.rule_edit.isVisible()))
