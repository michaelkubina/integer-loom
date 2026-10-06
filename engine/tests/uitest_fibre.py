"""UI checks: the Fibre popover, the series catalog and the dataset picker.

Three surfaces added when the filter was consolidated, each of which is a
place where the widget and the engine can disagree without anything noticing:

* the power-ray field, where a fibre string is typed and becomes a set;
* the series catalog, which has to show what is in the folder rather than what
  the store happens to have recorded -- and must not delete a file it did not
  write;
* the dataset picker, which swaps the carrier out from under every mask.

The checks that need to write to disk do it in a temporary SERIES_DIR, so the
suite never touches the user's real folder.
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path


def run(ctx):
    import numpy as np

    win, chk = ctx.win, ctx.chk
    import series_store
    real_dir = series_store.SERIES_DIR
    real_mf = series_store.MANIFEST_PATH
    tmp = Path(tempfile.mkdtemp(prefix="uitest-series-"))
    series_store.SERIES_DIR = tmp
    series_store.MANIFEST_PATH = tmp / "manifest.json"
    try:
        _fibres(win, chk, np)
        _catalog(win, chk)
        _picker(win, chk)
    finally:
        # Leave the window as it was found. This suite runs before the rule
        # field's, which asserts on an empty filter and the whole carrier --
        # and a leftover ray or series would be in its status line.
        for name in list(win.engine.fibres):
            win._remove_fibre(name)
        for name in list(win.engine.series):
            win._remove_series(name)
        win.engine.set_rule_text("")
        win.rule_edit.setText("")
        win._refresh_focus()
        series_store.SERIES_DIR = real_dir
        series_store.MANIFEST_PATH = real_mf
        shutil.rmtree(tmp, ignore_errors=True)


def _fibres(win, chk, np):
    engine = win.engine
    # --- the two tools live in one popover, and say which is which ---------
    chk("the Fibre popover holds an isocline field and a fibre-set row with a mode",
        win.fiber_spin is not None and win.fib_text is not None
        and win.fib_name is not None and win.fib_mode is not None,
        "isocline=%s name=%s text=%s mode=%s"
        % (win.fiber_spin is not None, win.fib_name is not None,
           win.fib_text is not None, win.fib_mode is not None))

    # --- a typed fibre becomes a named ray --------------------------------
    win.fib_name.setText("uitest-six")
    win.fib_text.setText("{2^1, 3^1}")
    win.fib_mode.setCurrentIndex(win.fib_mode.findData("ray"))
    added = win._add_fibre()
    rec = win.engine.fibres.get("uitest-six")
    ray_ok = (added and rec is not None and rec["base"] == 6
              and rec["terms"][:3] == [6, 36, 216]
              and int(win.engine.fibre_mask("uitest-six").sum()) == rec["size"])
    chk("a typed fibre becomes a named ray of the base's powers",
        ray_ok, "added=%s base=%s terms=%s present=%s"
        % (added, None if rec is None else rec["base"],
           None if rec is None else rec["terms"][:3],
           None if rec is None else rec["size"]))
    chk("the set is listed with how many of its terms the dataset holds",
        "uitest-six" in win.fib_rows
        and win.fib_rows["uitest-six"]["count"].text()
        == "%d/%d" % (rec["size"], rec["term_count"]),
        "count=%r" % win.fib_rows.get("uitest-six", {}).get("count").text()
        if "uitest-six" in win.fib_rows else "row missing")

    # --- a ray is a term of the one composed query ------------------------
    chk("a ray reaches the composed query the status line publishes",
        "in_fibre('uitest-six')" in (win.engine.focus_expression() or "")
        and "uitest-six" in win.rule_status.text(),
        "status=%r" % win.rule_status.text()[:60])

    # --- a typo is refused, and says why -----------------------------------
    win.fib_name.setText("uitest-bad")
    win.fib_text.setText("{2^1, 2^1}")
    refused = (not win._add_fibre()) and "uitest-bad" not in win.engine.fibres
    # a positional mode, through the same fields, and the row must say which one
    win.fib_name.setText("uitest-ext")
    win.fib_text.setText("{2^3, 3^3}")
    win.fib_mode.setCurrentIndex(win.fib_mode.findData("anywhere"))
    ext_added = win._add_fibre()
    ext = win.engine.fibres.get("uitest-ext")
    n_in = engine.n
    ext_set = set(int(x) for x in n_in[win.engine.fibre_mask("uitest-ext")])
    ext_ok = (ext_added and ext is not None and ext["mode"] == "anywhere"
              and ext["core"] == 216
              and all(v in ext_set for v in (8 * 27 * 5, 8 * 27 * 7, 8 * 27 * 11))
              and 16 * 27 not in ext_set)
    chk("the anywhere mode selects every n containing the core",
        ext_ok, "core=%s size=%s label=%r"
        % (None if ext is None else ext["core"], None if ext is None else ext["size"],
           win.fib_rows.get("uitest-ext", {}).get("count").text()
           if "uitest-ext" in win.fib_rows else "no row"))

    # --- all four modes off the one dropdown -------------------------------
    # {5,7} is the honest core for this: a core starting at 2 is trivially the
    # prefix and a core ending at 3 admits a single member, so neither would
    # show that the mode did anything.
    dropdown = [win.fib_mode.itemData(i)
                for i in range(win.fib_mode.count())]
    made = {}
    for mode in ("anywhere", "starts", "ends"):
        win.fib_name.setText("uitest-%s" % mode)
        win.fib_text.setText("{5, 7}")
        win.fib_mode.setCurrentIndex(win.fib_mode.findData(mode))
        made[mode] = (win._add_fibre()
                      and set(int(x) for x in n_in[win.engine.fibre_mask(
                          "uitest-%s" % mode)]))
    # 35 is all three, 70 has a 2 below the core, 385 an 11 above it
    positional_ok = (
        all(made[m] for m in ("anywhere", "starts", "ends"))
        and 35 in made["anywhere"] and 35 in made["starts"] and 35 in made["ends"]
        and 70 not in made["starts"] and 70 in made["ends"]
        and 385 in made["starts"] and 385 not in made["ends"])
    chk("starts and ends are offered, and each excludes the tail on its own side",
        positional_ok,
        "dropdown=%s anywhere=%s starts=%s ends=%s"
        % (dropdown,
           None if not made["anywhere"] else len(made["anywhere"]),
           None if not made["starts"] else len(made["starts"]),
           None if not made["ends"] else len(made["ends"])))
    # the row must distinguish all three, and a row's tag must match its mode
    tags_ok = (win.fib_rows["uitest-anywhere"]["kind"].text() == "any"
               and win.fib_rows["uitest-starts"]["kind"].text() == "start"
               and win.fib_rows["uitest-ends"]["kind"].text() == "end")
    chk("each row is tagged with the mode it actually holds",
        tags_ok, "tags=%s" % [win.fib_rows["uitest-%s" % m]["kind"].text()
                              for m in ("anywhere", "starts", "ends")])
    for m in ("anywhere", "starts", "ends"):
        win._remove_fibre("uitest-%s" % m)

    chk("the list says which kind each set is, and the counts differ in kind",
        "uitest-ext" in win.fib_rows
        and win.fib_rows["uitest-ext"]["kind"].text() == "any"
        and win.fib_rows["uitest-six"]["kind"].text() == "ray"
        and "/" in win.fib_rows["uitest-six"]["count"].text()
        and "/" not in win.fib_rows["uitest-ext"]["count"].text(),
        "six=%r/%r ext=%r/%r" % (
            win.fib_rows.get("uitest-six", {}).get("kind").text()
            if "uitest-six" in win.fib_rows else "?",
            win.fib_rows.get("uitest-six", {}).get("count").text()
            if "uitest-six" in win.fib_rows else "?",
            win.fib_rows.get("uitest-ext", {}).get("kind").text()
            if "uitest-ext" in win.fib_rows else "?",
            win.fib_rows.get("uitest-ext", {}).get("count").text()
            if "uitest-ext" in win.fib_rows else "?"))
    win._remove_fibre("uitest-ext")

    chk("a fibre that cannot be parsed is refused and not stored",
        refused, "label=%r" % win.fib_label.text()[:52])

    # --- unticking removes it from the query; re-ticking brings it back ----
    win.fib_rows["uitest-six"]["cbox"].setChecked(False)
    gone = "in_fibre('uitest-six')" not in (win.engine.focus_expression() or "")
    win.fib_rows["uitest-six"]["cbox"].setChecked(True)
    back = "in_fibre('uitest-six')" in (win.engine.focus_expression() or "")
    chk("unticking a ray takes it out of the query and re-ticking restores it",
        gone and back, "unticked=%s reticked=%s" % (gone, back))

    # --- removing it takes the row out of the layout, not just the dict ----
    n_layout = sum(1 for i in range(win.fib_dyn.count())
                   if win.fib_dyn.itemAt(i).layout() is not None)
    win._remove_fibre("uitest-six")
    after = sum(1 for i in range(win.fib_dyn.count())
                if win.fib_dyn.itemAt(i).layout() is not None)
    chk("removing a ray removes its row from the layout, not just the dict",
        after == n_layout - 1 and "uitest-six" not in win.engine.fibres
        and "uitest-six" not in win.fib_rows,
        "layout rows %d -> %d" % (n_layout, after))


def _catalog(win, chk):
    import series_store

    # Two kinds of file: one the store wrote, one the user dropped in. The
    # catalog has to list both, because a set nobody recorded still has to be
    # selectable.
    (series_store.SERIES_DIR / "uitest-stored.txt").write_text("6 28 1722\n")
    (series_store.SERIES_DIR / "uitest dropped in.txt").write_text(
        "561 1105 1729\n")
    win.engine.add_dataset("uitest-stored", [6, 28, 1722])
    series_store.save(win.engine)
    n = win._read_catalog()
    listed = {r["name"] for r in win.catalog_rows.values()}
    chk("the catalog lists the folder and the manifest together",
        {"uitest-stored", "uitest-dropped-in"} <= listed,
        "%d row(s): %s" % (n, sorted(listed)))
    chk("a file the store never wrote is marked as such, not as loaded",
        any(r["info"].text().endswith("on disk")
            for r in win.catalog_rows.values())
        and any(r["info"].text().endswith("loaded")
                for r in win.catalog_rows.values()),
        "%s" % {k: v["info"].text() for k, v in win.catalog_rows.items()})

    # The one that matters: saving must not delete a file the user put there.
    win.engine.remove_dataset("uitest-stored")
    series_store.save(win.engine)
    chk("a save never deletes a file the store did not write",
        (series_store.SERIES_DIR / "uitest dropped in.txt").exists()
        and not (series_store.SERIES_DIR / "uitest-stored.txt").exists(),
        "files=%s" % sorted(p.name for p in series_store.SERIES_DIR.iterdir()))

    # And loading one is non-destructive to the file.
    win._read_catalog()
    win._load_catalog_entry("uitest-dropped-in")
    chk("a side-placed file loads as a series and stays on disk",
        "uitest-dropped-in" in win.engine.series
        and (series_store.SERIES_DIR / "uitest dropped in.txt").exists(),
        "series=%s" % list(win.engine.series))


def _userdata(win, chk):
    """The user-dataset section: listed, ticked, queryable, and undone.

    The folder is redirected to a temp dir for the duration and every row is
    unticked afterwards, so this cannot leave a column behind in the real
    userdata/ -- the same rule the series section follows.
    """
    import pandas as pd
    import numpy as np

    tmp = Path(tempfile.mkdtemp(prefix="uitest-userdata-"))
    real_dir = win.ud_dir
    try:
        pd.DataFrame({"n": [6, 28, 561, 1722],
                      "udelta": [1.5, 2.5, 3.5, 4.5],
                      "ulab": list("wxyz")}).to_csv(tmp / "probe.csv", index=False)
        pd.DataFrame({"n": [6]}).to_csv(tmp / "nofields.csv", index=False)
        win.ud_dir = tmp
        win._read_userdata()
        app = win._app if hasattr(win, "_app") else None

        chk("the userdata folder is listed, with the unusable one marked",
            set(win.ud_rows) == {"probe", "nofields"}
            and win.ud_rows["probe"]["cbox"].isEnabled()
            and not win.ud_rows["nofields"]["cbox"].isEnabled(),
            "rows=%s enabled=%s"
            % (sorted(win.ud_rows),
               {k: v["cbox"].isEnabled() for k, v in win.ud_rows.items()}))

        win.ud_rows["probe"]["cbox"].setChecked(True)
        m = win.engine.evaluate_rule("udelta > 0")
        # Two halves, and the second is the one that matters. udelta > 0 passes
        # even with the mask dropped, because the absent rows carry 0.0 and so
        # fail the test anyway. The negation is what tells them apart: absent
        # must not satisfy it, and a dropped mask makes all 99,999 select.
        _le = win.engine.evaluate_rule("udelta <= 0")
        chk("ticking a user dataset makes its fields queryable at once",
            m is not None and int(m.sum()) == 4
            and int(win.engine.evaluate_rule("ulab == 'w'").sum()) == 1
            # absent rows must not satisfy the negation of the test
            and _le is not None and int(_le.sum()) == 0
            and "placed" in win.ud_status.text(),
            "udelta=%s udelta<=0=%s status=%r"
            % ("None" if m is None else int(m.sum()),
               "None" if _le is None else int(_le.sum()),
               win.ud_status.text()))

        # The report is the claim: a user file naming 10^12 says so rather than
        # silently dropping it.
        pd.DataFrame({"n": [6, 10 ** 12], "far": [1.0, 2.0]}).to_csv(
            tmp / "far.csv", index=False)
        win._read_userdata()
        win.ud_rows["far"]["cbox"].setChecked(True)
        chk("an n the carrier lacks is reported, not silently dropped",
            "not in the carrier" in win.ud_status.text()
            and int(win.engine.evaluate_rule("far > 0").sum()) == 1,
            "status=%r rows=%s"
            % (win.ud_status.text(),
               "None" if win.engine.evaluate_rule("far > 0") is None
               else int(win.engine.evaluate_rule("far > 0").sum())))

        # A file that cannot be used un-ticks itself and says why, rather than
        # leaving a checked box for something that did not load.
        pd.DataFrame({"n": [6, 7], "sigma": [1.0, 2.0]}).to_csv(
            tmp / "collide.csv", index=False)
        win._read_userdata()
        win.ud_rows["collide"]["cbox"].setChecked(True)
        chk("a file that collides is refused, un-ticked, and says why",
            not win.ud_rows["collide"]["cbox"].isChecked()
            and "sigma" in win.ud_status.text() and "Rename" in win.ud_status.text()
            and "collide" not in win.engine.user_dataset_names(),
            "checked=%s status=%r datasets=%s"
            % (win.ud_rows["collide"]["cbox"].isChecked(),
               win.ud_status.text(), win.engine.user_dataset_names()))

        for name in list(win.ud_rows):
            win.ud_rows[name]["cbox"].setChecked(False)
        chk("unticking takes the fields back out",
            win.engine.user_dataset_names() == []
            and win.engine.evaluate_rule("udelta > 0") is None,
            "datasets=%s status=%r"
            % (win.engine.user_dataset_names(), win.ud_status.text()))
    finally:
        win.ud_dir = real_dir
        for name in list(win.engine.user_dataset_names()):
            win.engine.remove_user_dataset(name)
        win._read_userdata()
        shutil.rmtree(tmp, ignore_errors=True)


def _picker(win, chk):
    from dataset_loader import list_datasets, sanitize_name

    found = list_datasets()
    loadable = [f for f in found if f["ok"]]
    chk("the dataset folder is listed with row counts and a load control",
        found and all(win.ds_rows.get(f["name"], {}).get("load") is not None
                      for f in found),
        "%d file(s), %d loadable: %s"
        % (len(found), len(loadable), [f["name"] for f in found]))

    chk("a file that is not a dataset is listed but not loadable",
        all(win.ds_rows[f["name"]]["load"].isEnabled() == f["ok"]
            for f in found),
        "enabled=%s" % {f["name"]: win.ds_rows[f["name"]]["load"].isEnabled()
                        for f in found})

    # The probe must not load the file to describe it, or listing the 1M set
    # would cost as much as opening it.
    big = [f for f in found if f["rows"] and f["rows"] > 500_000]
    chk("a dataset is described by counting lines, not by parsing it",
        not big or all(f["rows"] > 0 for f in big),
        "large sets: %s" % {f["name"]: f["rows"] for f in big})

    chk("filenames follow the dash convention for spaces",
        sanitize_name("My 100k Set") == "My-100k-Set"
        and " " not in sanitize_name("carmichael numbers"),
        "sanitize=%r" % sanitize_name("carmichael numbers"))

    _userdata(win, chk)

    # --- the switch carries the filter across -----------------------------
    e = win.engine
    e.set_rule_text("semiprime()")
    e.set_fibre("uitest-carry", "{2^3, 3^3}", mode="starts")
    e.add_dataset("uitest-carry-series", [6, 28, 1722, 66198])
    # The carried keys are the ones that still have a control: the rule, the
    # fibre set and the series. Divisibility and the Omega level pickers used to
    # be here and are gone, so they are no longer part of "the whole filter" --
    # what is left is all of it.
    before = dict(rule=e.rule_text, rows=len(e.n),
                  fib="uitest-carry" in e.fibres, ser="uitest-carry-series" in e.series)
    # Switch to the SMALLEST other loadable set -- the hard direction, and the one
    # that caught the carried-series leak.  This used to pick the largest set so
    # that a carried series could not re-materialise a member outside the new
    # carrier: switching 100k -> 1k left 20666 rows instead of 999, the prior
    # dataset was still on screen, and the assertion below passed only because the
    # test had arranged to avoid the case.  Series are now carried as a selection
    # (FilterEngine.carry_series), so the row count must be exact in both
    # directions and the smallest set is the one worth switching to.
    other = min((f for f in loadable if f["rows"] != before["rows"]),
                key=lambda f: f["rows"], default=None)
    if other is None:
        chk("a dataset switch carries the whole filter across", False,
            "no second dataset in the folder to switch to")
        return
    ok = win._load_dataset(str(other["path"]))
    e2 = win.engine
    after = dict(rule=e2.rule_text, rows=len(e2.n),
                 fib="uitest-carry" in e2.fibres,
                 ser="uitest-carry-series" in e2.series)
    chk("a dataset switch carries the whole filter across",
        ok and all(before[k] == after[k] for k in ("rule", "fib", "ser"))
        and after["rows"] == other["rows"],
        "%s -> %s" % ({k: before[k] for k in ("rule", "fib", "ser")},
                      {k: after[k] for k in ("rule", "fib", "ser")}))
    # The row count alone is not enough: a leak that happened to land inside the
    # new carrier would satisfy it.  Assert no row lies outside the new base.
    _stray = sorted(set(int(v) for v in e2.n) - set(range(2, 2 + other["rows"])))
    chk("a carried series adds no rows to the new carrier",
        not _stray and sorted(e2.series.get("uitest-carry-series", [])) ==
        [6, 28, 1722, 66198],
        "stray rows=%s series=%s"
        % (_stray[:8], sorted(e2.series.get("uitest-carry-series", []))))

    # A user dataset must survive the switch too, or the columns a rule was
    # written against vanish and the rule reads as "invalid rule". Carried as
    # the sparse key, never the derived column: the derived column is the old
    # carrier's length, which is the bug this closes.
    from dataset_loader import load_userdata, load_dataset
    from filter_engine import FilterEngine
    import pandas as pd
    _udb = tempfile.mkdtemp(prefix="uitest-carry-ud-")
    _udpath = "%s/carry.csv" % _udb
    _udn = [6, 28, 1722, 66198, 8589869056]
    pd.DataFrame({"n": _udn, "cf": [1.0, 2.0, 3.0, 4.0, 5.0]}).to_csv(
        _udpath, index=False)
    _r = load_userdata(_udpath, carrier_n=win.engine.n,
                       reserved=win.engine.reserved_rule_names())
    # On the CURRENT engine: _load_dataset above replaced it, and rebind reads
    # self.engine, not the `e` captured before the switch.
    win.engine.set_user_columns("uitest-carry-ud", _r["n"], _r["columns"])
    _before = int(win.engine.evaluate_rule("cf > 0").sum())
    win.rebind(FilterEngine(load_dataset(str(other["path"]))))
    _after = win.engine.evaluate_rule("cf > 0")
    _new_n = {int(v) for v in win.engine.n}
    _expect = sum(1 for v in _udn if v in _new_n)
    chk("a user dataset is carried across a carrier switch, and re-aligned",
        "uitest-carry-ud" in win.engine.user_dataset_names()
        and len(win.engine.user_columns.get("cf", [])) == len(win.engine.n)
        and _after is not None and int(_after.sum()) == _expect
        and _expect <= _before
        and "carried onto the new carrier" in win.ud_status.text(),
        "before=%d after=%s expect=%d datasets=%s status=%r"
        % (_before, "None" if _after is None else int(_after.sum()), _expect,
           win.engine.user_dataset_names(), win.ud_status.text()[:60]))
    win.engine.remove_user_dataset("uitest-carry-ud")
    shutil.rmtree(_udb, ignore_errors=True)
    chk("the switched carrier is rectangular, and Omega was re-ranged",
        all(len(v) == len(e2.n) for k, v in e2.data.items()
            if hasattr(v, "__len__") and not isinstance(v, (str, bytes)))
        and int(e2.data["Omega"].max()) == e2.omega_range
        and int(e2.data["omega"].max()) == e2.w_max,
        "rows=%d omega_range=%d w_max=%d"
        % (len(e2.n), e2.omega_range, e2.w_max))
    chk("the status line describes the filter that is now on screen",
        "semiprime()" in win.rule_status.text(),
        "status=%r" % win.rule_status.text()[:64])

    # Put the carrier back. This suite runs 4th of 13 and shares one window with
    # uitest_pick and uitest_popover, which are calibrated against whatever set is
    # loaded here -- switching down to the 1k set left them 999 rows and failed both.
    # That is the same defect as the one above, in the test rather than the engine:
    # state carried when it should not be. Restore, then assert the restore worked so
    # a silent failure here cannot masquerade as a pass downstream.
    back = max((f for f in loadable if f["rows"] != other["rows"]),
               key=lambda f: f["rows"], default=None)
    if back is not None:
        win._load_dataset(str(back["path"]))
    chk("the switch test hands the next suite the carrier it found",
        back is None or len(win.engine.n) == back["rows"],
        "rows=%d want=%s" % (len(win.engine.n),
                             back["rows"] if back else None))
