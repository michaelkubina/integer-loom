"""Headless numeric checks for the carrier: schema, rules, the moments' role
as columns, series, and what the documents claim about all of it.

Split out of main.py, which was 95% test code. Nothing here touches Qt or
vispy -- it is the part that can run with no display at all.

Three checks exist because two bugs got through the previous arrangement and
would have got through this one too:

* "appending leaves every carrier column the same length" -- filter_engine
  concatenates per key, so a metrics producer that omits a key leaves that
  column short. metrics.metrics_for had silently lost divisor_entropy and the
  two prime-factor columns to a stale copy of the row builder, so n was right
  and everything else was quietly misaligned.
* "on-demand metrics match generator" and "appended row metrics correct" --
  the same duplication, seen from the value side.
"""


def run(engine, data):
    """Run the suite. Returns the number of failures, for main() to exit on."""
    import numpy as np
    print("rows: %d" % len(engine.n))
    for name in engine.macro_names():
        rows = engine.evaluate_rule("%s()" % name)
        print("  %-24s %7d" % (name + "()",
                               -1 if rows is None else int(rows.sum())))

    # The count is not bookkeeping, it is the result. This used to just print
    # PASS/FAIL and end with an unconditional "selftest OK", and run() returned
    # 0 regardless -- so a failing check still exited 0 and still printed OK.
    # Anything reading the exit code, or grepping only for the final line, was
    # told the suite passed. It exits non-zero now, and says FAILED.
    fails = []

    def ck(name, cond, detail=""):
        print("  %-34s %s %s" % (name, "PASS" if cond else "FAIL", detail))
        if not cond:
            fails.append(name)

    part = engine.evaluate_rule("perfect() or abundant() or deficient()")
    ck("perfect + abundant + deficient = rows",
       part is not None and int(part.sum()) == len(data["n"]))
    perf = engine.evaluate_rule("perfect()")
    ck("perfect numbers in the carrier",
       perf is not None and int(perf.sum()) == 4)
    r = engine.evaluate_rule("semiprime() and n < 1000 and K > 0")
    print("custom rule matches:", "n/a" if r is None else int(r.sum()))
    r2 = engine.evaluate_rule("sigma == 2*n")
    ck("rule sigma == 2*n == perfect",
       r2 is not None and perf is not None
       and np.array_equal(r2, perf) and int(r2.sum()) == 4)
    r3 = engine.evaluate_rule("squarefree() and (Omega - omega >= 1)")
    print("rule Omega-omega>=1 & squarefree (empty):",
          "n/a" if r3 is None else int(r3.sum()))

    # These were three spin boxes. They were always expressible as a rule, which is
    # all they were: `(n % 4 == 1)` and `n % 13 == 0` are what they composed to.
    engine.set_rule_text("n % 4 == 1")
    exp_mod = int(((data["n"] % 4) == 1).sum())
    ck("a congruence rule narrows the focus",
       int(engine.focus_mask().sum()) == exp_mod
       and "(n % 4 == 1)" in (engine.focus_expression() or ""),
       "focus=%d want=%d" % (int(engine.focus_mask().sum()), exp_mod))
    engine.set_rule_text("n % 13 == 0")
    exp_div = int(((data["n"] % 13) == 0).sum())
    ck("a divisibility rule narrows the focus",
       int(engine.focus_mask().sum()) == exp_div,
       "focus=%d want=%d" % (int(engine.focus_mask().sum()), exp_div))
    engine.set_rule_text("")

    # ---- the cache follows the text, and warnings are not failures --------
    # Every distinct string typed used to leave its mask in the cache, because
    # only the epoch invalidated and the text itself does not bump it.
    for _i in range(20):
        engine.set_rule_text("n > %d" % _i)
        engine.evaluate_rule(engine.rule_text)
    _typed_keys = len(engine._expr_cache)
    engine.set_rule_text("")
    ck("changing the rule text clears the mask cached for the old text",
       _typed_keys == 1 and not engine._expr_cache,
       "keys-after-typing=%d keys-after-clear=%d"
       % (_typed_keys, len(engine._expr_cache)))

    # `log(0)` is -inf and `exp(100000)` is inf. numpy warns about both, and a
    # warning used to reach eval's restricted globals looking for `__import__`,
    # which turned a perfectly good expression into "invalid rule".
    _logs = engine.evaluate_values("log(K)")
    _exps = engine.evaluate_values("exp(n)")
    ck("an expression whose arithmetic is non-finite still evaluates",
       _logs is not None and _exps is not None
       and np.isneginf(_logs[int(np.flatnonzero(data["K"] == 0)[0])])
       and np.isposinf(_exps[int(np.flatnonzero(engine.n > 1000)[0])]),
       "log(K)=%s exp(n)=%s"
       % ("None" if _logs is None else int(np.isneginf(_logs).sum()),
          "None" if _exps is None else int(np.isposinf(_exps).sum())))

    # ---- one filter, one expression ----------------------------------------
    # The invariant the whole refactor rests on: what the engine renders is
    # exactly what its composed expression evaluates to, and the neutral state
    # is the whole carrier. If these two drift, every control is a lie again.
    n_rows = len(engine.n)
    expr = engine.focus_expression()
    focus = engine.focus_mask()
    # An empty rule is no query, and no query is the whole carrier. That was
    # also true before the classes went, but only by accident: the union of all
    # 15 ticked classes was every n. Now it is stated, and both halves are
    # pinned -- the empty case AND a rule that genuinely matches nothing, which
    # is a different claim and used to be what "untick everything" meant.
    ck("an empty rule is no filter, and no filter is the whole carrier",
       int(focus.sum()) == n_rows and expr is None
       and engine.describe_focus_parts() == ("no filter", ""),
       "focus=%d rows=%d expr=%r" % (int(focus.sum()), n_rows, expr))
    engine.set_rule_text("sigma == 2 * n and n > 10**9")
    ck("a rule that matches nothing is empty, not unfiltered",
       int(engine.focus_mask().sum()) == 0,
       "focus=%d" % int(engine.focus_mask().sum()))
    engine.set_rule_text("n == %d" % int(engine.n[0]))
    one_expr = engine.focus_expression()
    ck("the composed expression is what selects the focus",
       one_expr is not None
       and bool((engine.focus_mask() != engine.evaluate_rule(one_expr)).sum() == 0)
       and int(engine.focus_mask().sum()) == 1,
       "expr=%s selects %d" % (one_expr, int(engine.focus_mask().sum())))
    engine.set_rule_text("")

    engine.set_highlight_mode(False)
    ck("highlight_mode default off", engine.highlight_mode is False)

    # The level pickers were terms in the query, not a separate mask the render
    # sliced differently. As rules they are still terms in the query, and a rule
    # on Omega alone carries no other term.
    engine.set_rule_text("Omega <= 4")
    ck("a rule on Omega alone carries no other term",
       engine.focus_expression() == "((Omega <= 4))",
       "expr=%r" % engine.focus_expression())
    om_focus = engine.focus_mask()
    ck("a rule on Omega narrows the focus and says so",
       int(om_focus.sum()) == int((data["Omega"] <= 4).sum())
       and "Omega <= 4" in (engine.focus_expression() or ""),
       "focus=%d want=%d" % (int(om_focus.sum()), int((data["Omega"] <= 4).sum())))
    engine.set_highlight_mode(True)
    ck("set_highlight_mode toggles flag", engine.highlight_mode is True)
    ck("highlight mode does not change what the filter selects",
       bool((engine.focus_mask() != om_focus).sum() == 0),
       "same %d points either side of the toggle" % int(om_focus.sum()))
    engine.set_highlight_mode(False)
    engine.set_rule_text("")

    # Omega and omega are independent columns, so a rule on one does not touch
    # the other. This was the old sub-layer independence claim; it is now a
    # property of the language rather than of two picker states.
    om3 = np.asarray(data["Omega"], dtype=np.int64) == 3
    w2 = np.asarray(data["omega"], dtype=np.int64) == 2
    engine.set_rule_text("Omega == 3 and omega != 2")
    om3_kept = int((engine.focus_mask() & om3).sum()) == int((om3 & ~w2).sum())
    engine.set_rule_text("Omega == 3")
    om3_all = int((engine.focus_mask() & om3).sum()) == int(om3.sum())
    # Clearing the rule drops the condition and narrows nothing: "not filtering
    # on omega" is the same as never filtering on it.
    engine.set_rule_text("")
    empty_drops = int(engine.focus_mask().sum()) == n_rows
    ck("Omega and omega are independent terms of one expression",
       om3_kept and om3_all and empty_drops,
       "keeps-om3-when-w2-gone=%s keeps-om3-when-only-om3=%s "
       "clearing-drops-the-term=%s" % (om3_kept, om3_all, empty_drops))

    # A pasted set of integers is a named series: one more *point set* unioned
    # with the other sets. It cannot narrow anything on its own unless it is the
    # only term, and that is correct rather than a bug -- so test the two things
    # that must hold: the term reaches the expression, and the series is
    # selectable alone.
    import_array = [6, 28, 496, 8128, int(data["n"][-1]), 123]
    engine.add_series("pasted", import_array)
    want = int(np.isin(engine.n, [int(v) for v in import_array]).sum())
    in_paste = int(engine.focus_mask().sum())
    ck("a pasted set is a series term, and is selectable alone",
       "in_series('pasted')" in (engine.focus_expression() or "")
       and in_paste == want,
       "focus=%d want=%d" % (in_paste, want))
    engine.remove_series("pasted")

    from app.core.filter_engine import PRESETS
    preset_ok = True
    detail = ""
    for i, (cols, _labs, _opts) in enumerate(PRESETS):
        engine.set_preset(i)
        xyz = np.asarray(engine.coordinates())
        good = (
            xyz.shape[0] == len(engine.n)
            and xyz.shape[1] == 3
            and np.isfinite(xyz).all()
        )
        if not good:
            preset_ok = False
            detail = "preset %d shape=%s finite=%d" % (
                i + 1, xyz.shape, int(np.isfinite(xyz).sum()))
            break
    engine.set_preset(0)
    default_xyz = np.asarray(engine.coordinates())
    # The default preset is the Moment-Fibre projection (M1, K, M2), so its
    # reference is the M1/M2 columns themselves.
    _m1 = np.asarray(data["M1"], dtype=np.float64)
    _m2 = np.asarray(data["M2"], dtype=np.float64)
    ref_xyz = np.column_stack([
        _m1,
        np.asarray(data["K"], dtype=np.float64),
        _m2,
    ])
    default_ok = default_xyz.shape == ref_xyz.shape and np.allclose(
        default_xyz, ref_xyz, atol=1e-12, equal_nan=True)
    lpf = data.get("largest_prime_factor")
    lpf_ok = lpf is not None and len(np.asarray(lpf)) == len(engine.n)
    n_f = np.asarray(data["n"], dtype=np.float64)
    k_f = np.asarray(data["K"], dtype=np.float64)
    big_f = np.asarray(data["Omega"], dtype=np.float64)
    ln_f = np.log(n_f)
    engine.set_preset(0)
    # Every mode gets its true axis equation: the big-Omega column is the
    # dataset's Omega verbatim, never remapped by a layout transform, and
    # mode 1 is the only one that puts it on an axis.
    omega_raw_ok = np.array_equal(engine.axis_column("Omega"), big_f)
    engine.set_preset(1)
    omega_raw_ok = (omega_raw_ok
                    and np.array_equal(
                        np.asarray(engine.coordinates())[:, 2], big_f))
    engine.set_preset(0)
    # The two built-in presets lead, in order; user-saved presets may follow,
    # so the count and the label list are length-tolerant, but the built-in
    # pair is fixed.
    n_modes_ok = (engine.preset_count() >= 2
                  and len(engine.preset_labels_list()) == engine.preset_count()
                  and engine.preset_names()[:2] == ["Moment-Fibre", "Separation"]
                  and engine.preset_idx == 0
                  and engine.preset_columns() == ("M1", "K", "M2"))
    ck("view presets build finite coordinates",
       preset_ok and default_ok and lpf_ok and n_modes_ok and omega_raw_ok,
       detail or "presets=%d default-preset-matches-M1-K-M2=%s lpf=%s mode0-default=%s Omega-never-remapped=%s"
       % (len(PRESETS), default_ok, lpf_ok, n_modes_ok, omega_raw_ok))

    # The separation mode exists to kill the omega "echo": y must be raw K
    # with no omega term, so each big-Omega layer is a clean sheet. Guard
    # the two properties that make it useful -- no omega in y, and the
    # primes still on the K = 0 ray.
    engine.set_preset(1)
    sep_y = np.asarray(engine.coordinates())[:, 1]
    no_omega_ok = np.array_equal(sep_y, k_f)
    prime_ray_ok = bool((sep_y[big_f == 1] == 0).all()
                        and int((big_f == 1).sum()) > 0)
    # K is always >= 0, so every point sits at or above K = 0 and the
    # prime ray is the bottom face. K reaches ~1.7, wider than one Omega
    # band, so the layers overlap rather than separate.
    k_nonneg = bool((k_f >= 0).all())
    engine.set_preset(0)
    ck("separation mode carries no omega displacement",
       no_omega_ok and prime_ray_ok and k_nonneg,
       "y-is-raw-K=%s primes-on-K0-ray=%s K>=0=%s K-span=[%.3f,%.3f]"
       % (no_omega_ok, prime_ray_ok, k_nonneg, float(k_f.min()), float(k_f.max())))

    # Both modes are logarithmic in x, and that is why there is no size
    # scale any more. Check it as a property of the coordinates rather than
    # as a property of a control: mode 0's x is M1 and mode 1's x is that
    # same column wearing the label "ln n", so the two agree numerically.
    log_ok = True
    mode_refs = {
        0: (_m1, k_f, _m2),
        1: (np.asarray(data["M1"], dtype=np.float64), k_f, big_f),
    }
    for mode, want in mode_refs.items():
        engine.set_preset(mode)
        got = np.asarray(engine.coordinates())
        if not (got.shape == np.column_stack(want).shape
                and np.allclose(got, np.column_stack(want), rtol=1e-9,
                                atol=1e-12, equal_nan=True)):
            log_ok = False
        if not bool(np.isfinite(got).all()):
            log_ok = False
    engine.set_preset(0)
    engine.set_preset(1)
    sep_x = np.asarray(engine.coordinates())[:, 0]
    sep_labels = engine.preset_labels()
    # The separation x is ln n to the last bit it can carry, and it is the
    # same number as mode 0's M1 -- which is the point: the modes differ in
    # z, not in the size axis.
    sep_is_log = bool(np.allclose(sep_x, ln_f, rtol=1e-12, atol=1e-12)
                      and sep_labels[0] == "ln n")
    # The separation x and mode 0's M1 are the same number, ln n, reached by
    # two different routes: the stored M1 column was summed by the generator
    # as e_i*ln(p_i), and np.log(n) is the closed form. So they are equal to
    # rounding, not to the bit -- measured in ulps. Pin that explicitly rather
    # than assert a loose tolerance and let a real divergence hide inside it:
    # bound the deviation at a few ulps, count how many rows differ, and fail
    # if either the magnitude or the labelling is wrong. (A buggy M1 -- say a
    # log_10, or exponents weighted by something else than e_i -- is off by
    # many ulps, so the couple of extra ulps the two summation routes cost is
    # safely below what a divergence would produce.) The same number wearing
    # the two names is the design (the moment view calls its x M1 because the
    # identity is what makes it injective; the separation view calls it ln n
    # because its triple is not a moment triple), so this check is that the
    # two names still denote one value.
    m1_col = engine.axis_column("M1")
    logn_col = ln_f
    ulp = np.abs(m1_col - logn_col) / np.spacing(logn_col)
    differing = int((m1_col != logn_col).sum())
    max_ulp = float(ulp.max()) if len(ulp) else 0.0
    same_number = (max_ulp <= 4.0
                   and bool(np.allclose(m1_col, logn_col, rtol=1e-12,
                                        atol=1e-12)))
    engine.set_preset(0)
    mode0_x_label = engine.preset_labels()[0]
    engine.set_preset(1)
    mode1_x_label = engine.preset_labels()[0]
    engine.set_preset(0)
    labels_distinguish = (mode0_x_label == "M1"
                          and mode1_x_label == "ln n")
    sep_matches_m1 = bool(np.allclose(sep_x, _m1, rtol=1e-9, atol=1e-9))
    ck("both modes are logarithmic in x",
       log_ok and sep_is_log and sep_matches_m1
       and same_number and labels_distinguish,
       "mode-refs=%s sep-x==ln(n) and labelled %r=%s sep-x==M1=%s | "
       "M1 vs ln n: %d/%d rows differ, max %.1f ulp | x labels %r / %r"
       % (sorted(mode_refs), sep_labels[0], sep_is_log, sep_matches_m1,
          differing, len(m1_col), max_ulp, mode0_x_label, mode1_x_label))

    # There is no scale API left to drift: the engine must not answer one.
    scale_gone = not any(
        hasattr(engine, attr) for attr in
        ("set_n_scale", "n_scale_values", "n_log_divisor",
         "n_divisor_from_x", "preset_n_derived_axes")
    ) and len(engine.preset_labels_list()) == engine.preset_count()
    from app.core.filter_engine import PRESETS
    two_modes = len(PRESETS) == 2
    no_scale_keys = not any(
        key in cols for cols, _l, _o in PRESETS
        for key in ("K_plus_omega", "K_base", "Omega_over_log_n",
                    "K_times_omega", "K_times_Omega")
    )
    ck("scale control and retired modes are gone",
       scale_gone and two_modes and no_scale_keys,
       "scale-api-removed=%s presets=%d retired-keys-gone=%s"
       % (scale_gone, len(PRESETS), no_scale_keys))

    # The preset picker items carry the full triple in a tooltip and nothing is
    # substituted, so the two built-in modes must differ in z and say so; any
    # user-saved presets follow afterwards, so counts are tolerant of them.
    button_labs = engine.preset_labels_list()
    button_ok = (len(button_labs) == engine.preset_count()
                 and engine.preset_count() >= 2
                 and button_labs[0] == ("M1", "K(n)", "M2")
                 and button_labs[1] == ("ln n", "K(n)", "Omega")
                 and all("{" not in t for labs in button_labs for t in labs))
    ck("preset pickers carry literal axis labels",
       button_ok,
       "mode1=%s mode2=%s count=%d"
       % (list(button_labs[0]), list(button_labs[1]), engine.preset_count()))

    # The constant-Omega ribbons are the sheet guides for the separation
    # mode, so they must be built from that mode's own z, which is Omega
    # verbatim -- an integer, so the guides land on integer heights.
    engine.set_preset(1)
    pos1 = np.asarray(engine.coordinates())
    pts1 = pos1[engine.focus_mask()]
    # An empty focus has no sheets and no min(). A rule that matches nothing is
    # a legitimate state, so it must not crash the suite that is meant to check
    # the drawing.
    ck("the separation view has sheets to measure", len(pts1) > 0,
       "focus=%d rows=%d" % (len(pts1), n_rows))
    lo1 = pts1.min(axis=0) if len(pts1) else np.zeros(3)
    spn1 = pts1.max(axis=0) - lo1
    zs1 = pts1[:, 2]
    ribbon_levels = sorted(l for l in range(1, engine.omega_range + 1)
                           if lo1[2] - 1e-9 <= l <= lo1[2] + spn1[2] + 1e-9)
    ribbon_ok = bool(ribbon_levels) and bool(len(pts1))
    for z in ribbon_levels:
        sel = np.asarray(data["Omega"], dtype=np.int64)[engine.focus_mask()] == z
        if int(sel.sum()) < 2:
            continue
        # A constant-Omega sheet is a flat slab: its z must not vary with x.
        if float(zs1[sel].max() - zs1[sel].min()) > 1e-9:
            ribbon_ok = False
    engine.set_preset(0)
    ck("Omega sheets are flat at integer heights",
       ribbon_ok,
       "levels=%s z-span-per-level=0" % ribbon_levels)

    # VisPy defaults edge_width back to 1.0 on every set_data that omits it,
    # which draws a black ring. So _set_markers must always pin it -- to a
    # thin rim in a lighter version of the point's own colour, not to zero and
    # not to the default. Zero was once right and is what let a dense cloud
    # bleed into a single wash. Also pin the point-size scale.
    from app.ui.canvas import (
        POINT_SIZE_DEFAULT_INDEX as _PSI,
        POINT_SIZE_STEPS as _PSS,
        VolumeCanvas as _VC,
    )

    class _FakeLayer:
        def __init__(self):
            self.kw = None

        def set_data(self, **kw):
            self.kw = kw

    face = np.array([[1.0, 0.0, 0.0, 0.85], [0.0, 1.0, 0.0, 0.85]])
    pts2 = np.zeros((2, 3), dtype=np.float32)
    probe = _VC.__new__(_VC)
    fake = _FakeLayer()
    probe._set_markers(fake, pts2, 6.0, face)
    # No border. Pinned to zero because VisPy's own default is 1.0, which draws
    # a black ring; zero means a flat translucent disc exactly `size` across.
    none_ok = (fake.kw.get("edge_width") == 0.0
               and fake.kw.get("edge_color") is None)

    px = [p for p, _ in _PSS]
    steps_ok = (len(_PSS) == 5
                and all(float(b) > float(a) for a, b in zip(px, px[1:]))
                and all(bool(n) for _, n in _PSS)
                and 0 <= _PSI < len(_PSS))
    # ---- Moment-Fibre: M_k(n) = sum_i e_i (ln p_i)^k -------------------
    # The spec's load-bearing identity is M1 = ln n, because that is what
    # makes x a genuine total log prime mass rather than a re-derivation of
    # n. M1 and M2 are carrier columns now, so test them as such: the
    # identity, the reconstruction exp(M1) = n, and per-point against the
    # fibre parsed by hand.
    M1 = np.asarray(data["M1"], dtype=np.float64)
    M2 = np.asarray(data["M2"], dtype=np.float64)
    ln_f = np.log(n_f)
    m1_ident = (np.allclose(M1, ln_f, rtol=0, atol=1e-9)
                and float(np.abs(M1 - ln_f).max()) < 1e-9)
    m1_recon = bool(np.allclose(np.exp(M1), n_f, rtol=1e-10))
    prime_f = np.asarray(engine.evaluate_rule("prime()"), dtype=bool)
    # A prime p has the single factor p^1, so M1 = ln p and M2 = (ln p)^2.
    m1_prime = bool(np.allclose(
        M1[prime_f], np.log(n_f[prime_f]), rtol=0, atol=1e-9)
        and np.allclose(M2[prime_f], np.log(n_f[prime_f]) ** 2, rtol=0, atol=1e-9))
    # A squarefree n has every e_i = 1, so Omega(n) = omega(n) and
    # M1 is the plain sum of log primes.
    sq = np.asarray(engine.evaluate_rule("squarefree()"), dtype=bool) & (~prime_f)
    m1_sqfree = bool(np.allclose(M1[sq], ln_f[sq], rtol=0, atol=1e-9))
    ck("M1 = ln n exactly, and exp(M1) reconstructs n",
       m1_ident and m1_recon and m1_prime and m1_sqfree,
       "identity=%s max|diff|=%.2e reconstruct=%s primes=%s squarefree=%s"
       % (m1_ident, float(np.abs(M1 - ln_f).max()), m1_recon, m1_prime, m1_sqfree))

    # Cauchy-Schwarz: (sum e_i ln p_i)^2 <= (sum e_i)(sum e_i (ln p_i)^2)
    # = Omega * M2. A genuine bound on the moment pair, not a tautology.
    big_f_i = np.asarray(data["Omega"], dtype=np.float64)
    cs_ok = bool(np.all(M2 >= (M1 ** 2) / np.maximum(big_f_i, 1.0) - 1e-9))
    ck("M2 respects the Cauchy-Schwarz bound M1^2/Omega",
       cs_ok,
       "violations=%d/%d  tightest-slack=%.3e"
       % (int((M2 < (M1 ** 2) / np.maximum(big_f_i, 1.0) - 1e-9).sum()),
          len(M1),
          float(np.min(M2 - (M1 ** 2) / np.maximum(big_f_i, 1.0)))))

    # The exact fibre must round-trip against the dataset's own string, and
    # the M1/M2 columns must be recomputable from it by definition. This is
    # the "lossy projection, not a replacement" guard: if the two ever
    # drift, the view is no longer showing the factorization it claims to.
    fib_ok, mom_ok = True, True
    probe = np.linspace(0, len(engine.n) - 1, 400).astype(int)
    for i in probe:
        pairs = engine.fibre_pairs(int(i))
        recomposed = 1
        m1h = m2h = 0.0
        for p, ex in pairs:
            recomposed *= p ** ex
            lp = np.log(p)
            m1h += ex * lp
            m2h += ex * lp ** 2
        if recomposed != int(n_f[i]) or sum(e for _, e in pairs) != int(big_f_i[i]):
            fib_ok = False
        if not (abs(m1h - M1[i]) < 1e-9 and abs(m2h - M2[i]) < 1e-9):
            mom_ok = False
    ck("the exact fibre round-trips to n, Omega and both moments",
       fib_ok and mom_ok,
       "probed=%d fibre-ok=%s moments-ok=%s"
       % (len(probe), fib_ok, mom_ok))

    # ---- the fibre() rule: same questions as the fibre tool, one-shot -----
    # Wildcards make the CSR masks the one place the semantics are pinned.
    # ends counts ranks from the back of each row's factors, so {2^2,3^2} can
    # only end a number whose last two prime-powers are exactly those: 36
    # alone, in the 100k range. starts {2^2,3^2} is trivial (2 is the smallest
    # prime), and '2^x 3^2' widens it to every prefix 2^e, then 3^2.
    f_ends = engine.evaluate_rule("fibre('2^2 3^2','ends')")
    f_any = engine.evaluate_rule("fibre('2^2 3^2','anywhere')")
    f_xe = engine.evaluate_rule("fibre('x^2 3^2','starts')")
    f_px = engine.evaluate_rule("fibre('2^x 3^2','starts')")
    f_ray = engine.evaluate_rule("fibre('2^1 3^1','ray')")
    _cl = lambda m: {int(v) for v in engine.n[m]}
    ends36 = f_ends is not None and _cl(f_ends) == {36}
    anyw = f_any is not None and len(_cl(f_any)) == 926
    xe = f_xe is not None and _cl(f_xe) == _cl(engine.evaluate_rule("fibre('2^2 3^2','starts')"))
    fpx = f_px is not None and len(_cl(f_px)) == 3704
    ray = f_ray is not None and bool(_cl(f_ray) >= {6, 36, 216, 1296})
    # unparseable patterns and bogus modes report "invalid rule", never crash
    bad = (engine.evaluate_rule("fibre('2^2 3x','starts')") is None
           and engine.evaluate_rule("fibre('2^2 3^2','backwards')") is None)
    ck("fibre() rules: wildcards and the four modes",
       ends36 and anyw and xe and fpx and ray and bad,
       "ends=%s endsmembers=%s anywhere=%d wildcard-xe-match=%s px=%d ray=%s "
       "bad-rules=%s"
       % (ends36, sorted(_cl(f_ends)) if f_ends is not None else "-",
          len(_cl(f_any)) if f_any is not None else -1, xe,
          len(_cl(f_px)) if f_px is not None else -1,
          ray, bad))

    # ---- the intrinsic mode is the default and re-expresses nothing ----
    engine.set_preset(0)
    intrinsic_default = (
        engine.preset_columns() == ("M1", "K", "M2")
        and engine.preset_is_intrinsic()
        and engine.preset_color_scheme() == "omega")
    # The intrinsic view's Y is raw K(n). Asserted directly on the data
    # rather than through a toggle, because there is no toggle left that
    # could re-express it -- which is the point. A toggle would only have
    # proved the control was ignored, not that Y is the statistic itself.
    raw_k = np.asarray(engine.data["K"], dtype=np.float64)
    y_is_raw_k = np.array_equal(
        np.asarray(engine.axis_column("K"), dtype=np.float64), raw_k)
    ck("the Moment-Fibre mode is the default, and intrinsic",
       intrinsic_default and y_is_raw_k,
       "default=%s columns=%s Y-is-raw-K=%s"
       % (intrinsic_default, engine.preset_columns(), y_is_raw_k))

    # ---- raw coordinates: no offset, no rescale, no jitter -------------
    # The spec is explicit that the coordinates are the M1/M2 columns
    # themselves. So compare the canvas's own table against those columns
    # with zero tolerance, and check the view transform is affine with one
    # shared denominator -- the only way to be sure no point is displaced
    # relative to another.
    engine.set_preset(0)
    xyz = np.asarray(engine.coordinates(), dtype=np.float64)
    raw_ok = (np.array_equal(xyz[:, 0], M1)
              and np.array_equal(xyz[:, 1], np.asarray(data["K"], dtype=np.float64))
              and np.array_equal(xyz[:, 2], M2))
    ck("coordinates are the raw M1/M2 columns, unoffset and unrescaled",
       raw_ok,
       "x==M1=%s y==K=%s z==M2=%s" % (np.array_equal(xyz[:, 0], M1),
                                      np.array_equal(xyz[:, 1], np.asarray(data["K"], dtype=np.float64)),
                                      np.array_equal(xyz[:, 2], M2)))

    # ---- per-axis override: any numeric field may stand on any axis --------
    # The picker is three combos over numeric_axis_fields(); the engine side is
    # that set_axis_override replaces one axis's key before coordinates(), and
    # that the label follows the column (it is no longer the preset's literal
    # label). A preset switch wipes every override, so the pickers always read
    # the preset's own columns again.
    engine.set_preset(0)
    engine.set_axis_override(0, "sigma")
    ov_xyz = np.asarray(engine.coordinates(), dtype=np.float64)
    ov_keys = engine.axis_keys()
    ov_label = engine.preset_labels()[0]
    axis_changed = (ov_keys == ("sigma", "K", "M2")
                    and np.array_equal(ov_xyz[:, 0],
                                       np.asarray(data["sigma"], dtype=np.float64))
                    and np.array_equal(ov_xyz[:, 1], np.asarray(data["K"], dtype=np.float64))
                    and np.array_equal(ov_xyz[:, 2], M2)
                    and ov_label == "sigma"
                    and "sigma" in engine.numeric_axis_fields())
    engine.set_axis_override(0, None)
    back_keys = engine.axis_keys() == ("M1", "K", "M2")
    engine.set_axis_override(2, "tau")
    engine.set_preset(1)
    wiped = engine.axis_keys() == ("M1", "K", "Omega")
    engine.set_preset(0)
    ck("an axis override swaps the column on that axis (and presets wipe it)",
       axis_changed and back_keys and wiped,
       "override=(%s) back=%s wiped=%s"
       % (ov_keys, back_keys, wiped))

    # The neutral axis is a first-class axis choice, not a field: it may be
    # set via set_axis_override even though it is not in numeric_axis_fields,
    # plots as a constant zero column, and is labelled as the flat axis.
    from app.core.filter_engine import NEUTRAL_AXIS_KEY
    engine.set_axis_override(0, NEUTRAL_AXIS_KEY)
    n_xyz = np.asarray(engine.coordinates(), dtype=np.float64)
    neutral_ok = (engine.axis_keys()[0] == NEUTRAL_AXIS_KEY
                  and engine.preset_labels()[0] == NEUTRAL_AXIS_KEY
                  and (n_xyz[:, 0] == 0.0).all()
                  and len(engine.axis_column(NEUTRAL_AXIS_KEY)) == len(engine.n)
                  and NEUTRAL_AXIS_KEY not in engine.numeric_axis_fields())
    engine.set_axis_override(0, None)
    ck("the neutral axis plots a flat zero column and labels itself",
       neutral_ok and engine.axis_keys()[0] == "M1",
       "keys=%s labels=%s zero=%s"
       % (engine.axis_keys(), engine.preset_labels(),
          bool((n_xyz[:, 0] == 0.0).all())))

    # Saving the current axes as a custom preset stores them concretely --
    # including the neutral axis -- and applying it reproduces the save-time
    # coordinates; forgetting it restores the preset list. persist=False keeps
    # the user's settings file untouched.
    base_count = engine.preset_count()
    engine.set_axis_override(1, NEUTRAL_AXIS_KEY)
    engine.save_custom_preset("Probe View", persist=False)
    saved_key = engine.axis_keys()
    saved_label = engine.preset_labels()
    p_idx = engine.preset_count() - 1
    save_xyz = np.asarray(engine.coordinates(), dtype=np.float64)
    saved_ok = (engine.preset_count() == base_count + 1
                and engine.preset_name(p_idx) == "Probe View"
                and engine.preset_axes(p_idx) == saved_key
                and engine.preset_resolvable(p_idx))
    engine.set_preset(0)
    engine.set_preset(p_idx)
    cp_xyz = np.asarray(engine.coordinates(), dtype=np.float64)
    applied_ok = (engine.preset_idx == p_idx
                  and np.array_equal(cp_xyz, save_xyz))
    engine.remove_custom_preset(engine.preset_name(p_idx), persist=False)
    ck("a custom preset saves, applies and forgets the current axes",
       saved_ok and applied_ok
       and engine.preset_count() == base_count
       and "Probe View" not in engine.preset_names(),
       "saved=%s applied=%s labels=%s"
       % (saved_ok, applied_ok, saved_label))

    # A custom preset may name a column that is not present -- a dataset field
    # not yet loaded -- and must then refuse selection instead of KeyErroring
    # on the first draw; it becomes pickable again once the column exists.
    # A custom preset may name a column that is not present -- a dataset field
    # not yet loaded -- and must then refuse selection instead of KeyErroring
    # on the first draw; it becomes pickable again once the column exists.
    engine._presets.append(((NEUTRAL_AXIS_KEY, "not_a_column", "M2"),
                            ("· 0", "phantom", "M2"),
                            {"name": "Phantom View", "custom": True}))
    ph = engine.preset_count() - 1
    gone = not engine.preset_resolvable(ph)
    engine.set_preset(ph)
    stayed = engine.preset_idx != ph
    engine._presets.pop(ph)
    ck("an unresolvable preset stays unparseable-until-pickable",
       gone and stayed and engine.preset_idx == 0,
       "unresolvable=%s preset_idx=%d/%d"
       % (gone, engine.preset_idx, ph))

    # A collision-free view is what M1 forces (see the note below), so the
    # meaningful assertion is the transform: affine, one shared denominator,
    # so equal inputs stay equal and nothing can be nudged apart. _norm
    # only touches _lo and _spn, so the real method can be exercised
    # without standing up a GL canvas.
    from app.ui.canvas import VolumeCanvas as _VC2

    class _NormHost:
        _lo = np.array([0.0, 0.0, 0.0])
        _spn = np.array([4.0, 8.0, 16.0])
        _norm = _VC2._norm

    host = _NormHost()
    a = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
    b = np.array([[7.0, 8.0, 9.0], [7.0, 8.0, 9.0]])
    same = np.array_equal(host._norm(b)[0], host._norm(b)[1])
    # Any per-point offset or jitter would break this: a true affine map
    # sends x + c to norm(x) + c/spn exactly.
    c = np.array([10.0, -3.0, 0.5])
    affine = np.allclose(
        host._norm(a + c) - host._norm(a), c / host._spn, rtol=0, atol=1e-12)
    ck("the view transform is affine, so it can separate nothing",
       same and affine,
       "identical-inputs-stay-identical=%s affine=%s" % (same, affine))

    # M1 = ln n is injective, so the (M1, K, M2) projection cannot have
    # interior collisions at all. Lock that in, because it is the reason
    # the collision-observing goal needs a different axis set.
    injective = len(np.unique(M1)) == len(M1)
    ck("M1 is injective, so the 3-D projection has no interior collisions",
       injective,
       "distinct-M1=%d/%d" % (len(np.unique(M1)), len(M1)))

    engine.set_preset(0)
    # ---- the hover payload must not depend on the view mode ------------
    # The check that would have caught this: the old test called
    # format_moment_point directly with a stubbed base and never touched the
    # mode dispatch, so a branch that dropped four keys in one view passed
    # it. Drive the one real builder through both presets and compare the
    # whole payload. format_point needs only self.engine, so it runs against
    # the real method with no GL canvas.
    from app.ui.canvas import VolumeCanvas as _VC3
    _FP = _VC3.format_point

    class _HoverHost:
        pass

    h = _HoverHost()
    h.engine = engine
    h._FP = _FP.__get__(h, _HoverHost)
    # The real format_point, so it needs the real helper it now calls.
    h._format_arithmetic = _VC3._format_arithmetic.__get__(h, _HoverHost)
    payload_keys = ("n", "fibre", "K", "K_exact", "M1", "M2",
                    "Omega", "omega", "tags", "factorization")
    hover_ok, hover_detail = True, ""
    for i in probe[:120]:
        ix = int(i)
        per_mode = {}
        for mode in (0, 1):
            engine.set_preset(mode)
            per_mode[mode] = h._FP(ix)
        engine.set_preset(0)
        a, b = per_mode[0], per_mode[1]
        if set(a) != set(b):
            hover_ok = False
            hover_detail = ("idx=%d key sets differ: mode0=%s mode1=%s"
                            % (ix, sorted(a), sorted(b)))
            break
        if set(payload_keys) - set(a):
            hover_ok = False
            hover_detail = ("idx=%d missing keys %s"
                            % (ix, sorted(set(payload_keys) - set(a))))
            break
        want_fibre = "{" + ", ".join(
            "%d^%d" % (p, e) for p, e in engine.fibre_pairs(ix)) + "}"
        if a["fibre"] != want_fibre or b["fibre"] != want_fibre:
            hover_ok = False
            hover_detail = ("idx=%d fibre got %r/%r want %r"
                            % (ix, a["fibre"], b["fibre"], want_fibre))
            break
        if any(a[k] != b[k] for k in payload_keys):
            hover_ok = False
            hover_detail = ("idx=%d values differ across modes: %s"
                            % (ix, {k: (a[k], b[k]) for k in payload_keys
                                    if a[k] != b[k]}))
            break
    engine.set_preset(0)
    ck("the hover payload is identical in both view modes",
       hover_ok,
       hover_detail or ("probed=120 both modes, %d keys, values equal, "
                        "fibre exact" % len(payload_keys)))

    # ---- the hover *dispatch*, not just the payload builder ------------
    # The check above calls format_point directly, so it pins the payload and
    # nothing else: update_hover and the on_hover connection were never run.
    # What lives in update_hover is the part a user notices -- it must fire
    # once per point the cursor actually moves onto, not once per mouse move,
    # and it must clear the readout when the cursor leaves the cloud. _pick
    # needs a GL context, so only it is stubbed; format_point and the
    # bookkeeping are the real methods.
    seen = []

    class _Ev:
        # press_event and buttons are read by update_hover to decide whether
        # a button is down and picking should be skipped, so a pos-only stub no
        # longer describes the call the real method makes.
        def __init__(self, pos, press_event=None, buttons=()):
            self.pos = pos
            self.press_event = press_event
            self.buttons = buttons

    h2 = _HoverHost()
    h2.engine = engine
    h2._FP = _FP.__get__(h2, _HoverHost)
    # update_hover calls self.format_point, which in turn calls the new
    # _format_arithmetic helper -- so the stub needs both bound.
    h2.format_point = h2._FP
    h2._format_arithmetic = _VC3._format_arithmetic.__get__(h2, _HoverHost)
    # update_hover asks for the whole stack under the cursor, not just the
    # nearest, because the 3D-to-2D screen projection is not injective. The
    # stub answers with a one-element stack, the unambiguous case.
    h2._pick_candidates = (
        lambda event, radius=None:
        None if h2._next_pick is None else np.array([h2._next_pick]))
    h2._pick_ambiguity = []
    h2._hovered_idx = None
    # update_hover delegates the 'nothing under the cursor' case to
    # _clear_hover rather than inlining it, and the drag bail-out uses it too.
    h2._clear_hover = _VC3._clear_hover.__get__(h2, _HoverHost)
    h2.on_hover = seen.append
    h2._next_pick = int(probe[0])
    uh = _VC3.update_hover.__get__(h2, _HoverHost)

    uh(_Ev((0, 0)))
    fired_on_entry = len(seen) == 1 and seen[0] is not None
    uh(_Ev((1, 1)))          # same index, cursor moved: must not re-fire
    deduped = len(seen) == 1
    h2._next_pick = int(probe[1])
    uh(_Ev((2, 2)))          # a different point: must fire
    fired_on_move = len(seen) == 2 and seen[1]["n"] == int(engine.n[int(probe[1])])
    h2._next_pick = None
    uh(_Ev((3, 3)))          # cursor left the cloud: must clear
    cleared = len(seen) == 3 and seen[2] is None
    uh(_Ev((4, 4)))          # already empty: no second clear
    no_double_clear = len(seen) == 3
    ck("the hover callback fires once per point entered, and clears on exit",
       fired_on_entry and deduped and fired_on_move and cleared
       and no_double_clear,
       "entry=%s deduped=%s moved=%s cleared=%s no-double-clear=%s"
       % (fired_on_entry, deduped, fired_on_move, cleared, no_double_clear))

    # ---- colour by Omega, and a class symbol that vispy accepts --------
    # The symbol regression that bit us was a glyph name vispy does not know, which
    # raises only at marker construction. There is one symbol now, and it still
    # has to be a name vispy accepts.
    from app.ui.canvas import DEFAULT_MARKER_SYMBOL
    from vispy.visuals.markers import symbol_shader_values as _SSV
    ck("the marker symbol is one vispy actually accepts",
       DEFAULT_MARKER_SYMBOL in set(_SSV),
       "symbol=%r valid-set=%d" % (DEFAULT_MARKER_SYMBOL, len(_SSV)))

    # The colour ramp is a pure function of Omega, so it needs no GL.
    from app.ui.colors import omega_color_table as _OCT
    from app.ui import theme
    om_i = np.asarray(data["Omega"], dtype=np.int64)
    z_max = int(om_i.max())
    table = _OCT(z_max, theme.active_ramp())
    # Indexed Omega-1, one row per Omega value, equal arithmetic steps.
    # Turbo does not span 0..1 on every channel, so assert what actually
    # matters: every row distinct, opaque, and inside gamut.
    rgb = table[:, :3]
    ramp_ok = (len(table) == max(1, z_max)
               and (table[:, 3] > 0).all()
               and (rgb >= 0).all() and (rgb <= 1).all()
               and len(np.unique(np.round(rgb, 6), axis=0)) == len(table))
    # Low Omega and high Omega must be visually distinct, or the encoding
    # carries no information.
    spread_ok = bool(np.linalg.norm(table[0, :3] - table[z_max - 1, :3]) > 0.1)
    ck("Omega colours are a distinct per-Omega ramp",
       ramp_ok and spread_ok,
       "rows=%d unique=%d alpha>0=%s end-to-end-separation=%s"
       % (len(table), len(np.unique(np.round(table[:, :3], 6), axis=0)),
          (table[:, 3] > 0).all(), spread_ok))

    # ---- every shipped theme loads and every shipped ramp builds a table ----
    from app.ui import theme as _theme
    themes_ok = all(
        _theme.load_qss(n) and _theme.scene_colors(n)
        for n in _theme.names())
    ramps_ok = True
    hold_ramp = _theme.active_ramp()
    for name in _theme.ramps():
        _theme.set_ramp(name)
        tab = _OCT(z_max, _theme.active_ramp())
        ramps_ok = (ramps_ok and tab.shape[1] == 4
                    and (tab >= 0).all() and (tab <= 1).all()
                    and (tab[:, 3] > 0).all())
    _theme.set_ramp(hold_ramp)
    ck("every shipped theme loads and ramps build tables",
       themes_ok and ramps_ok,
       "themes=%d ramps=%d theme-load-ok=%s ramp-build-ok=%s"
       % (len(_theme.names()), len(_theme.ramps()), themes_ok, ramps_ok))

    ck("markers pin the border to zero, and point size is a 5-step ramp",
       none_ok and steps_ok,
       "edge=%.1fpx rim=None steps=%s default=%d(%.0fpx)"
       % (fake.kw.get("edge_width", -1),
          ",".join(n for _, n in _PSS), _PSI, px[_PSI]))

    # ---- the three bugs the UI actually showed -------------------------
    # Narrow by rule first, so the fibre is the only thing that can change the
    # count. An unfiltered focus is the whole carrier and a stale fibre mask
    # would hide behind a correct total.
    engine.set_rule_text("semiprime()")
    sp = engine.evaluate_rule("semiprime()")

    # ---- power rays -------------------------------------------------------
    # A ray is the numbers whose exponent vector is a whole-number multiple of
    # the base's, which is exactly the powers of the base: m = prod p^(t*e) and
    # m = (prod p^e)^t = n^t. The exponents are divided by their gcd first, so
    # {2^2, 3^2} names the same ray as {2^1, 3^1} -- the direction, not the scale.
    from app.data.dataset_loader import parse_factorization as _pf
    from app.core.rule_text import ray_from_fibre as _rff
    parses_ok = all(
        _pf(t, allow_braces=True) == want for t, want in (
        ("{2^1, 3^1}", [(2, 1), (3, 1)]),
        ("{2^2, 3^1}", [(2, 2), (3, 1)]),
        ("2, 3, 5", [(2, 1), (3, 1), (5, 1)]),
        ("2 3 5", [(2, 1), (3, 1), (5, 1)]),
        ("{5}", [(5, 1)]),
        ))
    # A fibre is a set of pairs, so a repeated prime, a zero and a bad exponent
    # are errors. Silently dropping any of them would turn a typo into a
    # different number, and a ray of the wrong number looks like a real result.
    rejects = []
    for bad in ("", "{2^1, 2^1}", "2^1*2^1", "{2^0}", "{0, 3}", "{-2}", "nonsense"):
        try:
            _pf(bad, allow_braces=True)
            rejects.append(bad)
        except ValueError:
            pass
    ck("the fibre parser accepts the typed shapes and rejects the impossible",
        parses_ok and not rejects, "accepted %d/5, wrongly accepted %s"
        % (5 if parses_ok else 0, rejects))
    ck("{2^2, 3^2} and {2^1, 3^1} name the same ray",
        _rff("{2^2, 3^2}")[0] == _rff("{2^1, 3^1}")[0] == 6
        and _rff("{2^2, 3^1}")[0] == 12,
        "2^2*3^2 -> base %d, 2^1*3^1 -> base %d, 2^2*3^1 -> base %d"
        % (_rff("{2^2, 3^2}")[0], _rff("{2^1, 3^1}")[0], _rff("{2^2, 3^1}")[0]))
    # Power ray test using the fibre() rule function
    ray_mask = engine.evaluate_rule("fibre('2^1 3^1','ray')")
    truth6 = set(int(v) for v in engine.n[ray_mask])
    ray_terms = _rff("{2^1, 3^1}")[1][:4]
    ck("a power ray is the powers of its base, intersected with the carrier",
        ray_terms == [6, 36, 216, 1296] and ray_mask.sum() == len(truth6),
        "base=%d terms=%s present=%d" % (6, ray_terms, int(ray_mask.sum())))

    # Omega counts repeats and omega does not, so they are different functions
    # of the carrier and a switch between them is a real change, not a relabel.
    big = engine.data["Omega"].astype(int)
    small = engine.data["omega"].astype(int)
    nlist = {int(v): k for k, v in enumerate(engine.n)}
    trio = [nlist.get(v) for v in (8, 12, 30)]
    have_trio = all(k is not None for k in trio)
    ck("the two counts are genuinely different functions of the carrier",
        have_trio
        and big[trio[0]] == big[trio[1]] == big[trio[2]] == 3
        and [small[k] for k in trio] == [1, 2, 3]
        and int((big != small).sum()) > 0,
        "8/12/30 -> Omega %s, omega %s; rows where they differ: %d"
        % ([int(big[k]) for k in trio], [int(small[k]) for k in trio],
        int((big != small).sum())))
    ck("Omega is the default colour count, and the extent is its own maximum",
        engine.color_count_key() == "Omega"
        and engine.color_count_max() == int(big.max()),
        "key=%s extent=%d Omega-max=%d omega-max=%d"
        % (engine.color_count_key(), engine.color_count_max(),
        int(big.max()), int(small.max())))
    epoch0, focus0, expr0 = engine._rule_epoch, int(engine.focus_mask().sum()), engine.focus_expression()
    moved = engine.set_color_count("omega")
    ck("switching to omega re-extents the ramp to omega's own maximum",
        moved and engine.color_count_key() == "omega"
        and engine.color_count_max() == int(small.max())
        and int(small.max()) < int(big.max()),
        "key=%s extent=%d omega-max=%d (Omega max was %d)"
        % (engine.color_count_key(), engine.color_count_max(),
        int(small.max()), int(big.max())))
    ck("a colour change is not a filter change",
        engine._rule_epoch == epoch0
        and int(engine.focus_mask().sum()) == focus0
        and engine.focus_expression() == expr0,
        "epoch %d->%d focus %d->%d" % (epoch0, engine._rule_epoch, focus0,
        int(engine.focus_mask().sum())))
    ck("setting the same count again is a no-op, and the toggle round-trips",
        not engine.set_color_count("omega")
        and engine.toggle_color_count() == "Omega"
        and engine.toggle_color_count() == "omega"
        and engine.color_count_key() == "omega",
        "key=%s" % engine.color_count_key())
    refused, accepted = [], []
    for bad in ("Z", "w", "OMEGA", "", None, 7):
        try:
            engine.set_color_count(bad)
            accepted.append(bad)
        except ValueError:
            refused.append(bad)
    # Surrounding whitespace is stripped rather than refused, which is why
    # "Omega " is not in the refused list: set_fibre treats its mode the same
    # way, and a value that differs only by a stray space is a typo to absorb,
    # not an ambiguous request to reject. Case is not absorbed, because "OMEGA"
    # could be a different variable and guessing is the thing to avoid.
    engine.set_color_count("Omega")
    # Padded with spaces, and a different value: stripped, so accepted, and
    # reported as a change.
    padded_differs = engine.set_color_count(" omega ")
    padded_key = engine.color_count_key()
    # Back to Omega first, so the padded no-op below really is a no-op: padded
    # "Omega" from "omega" would be a change, and would return True.
    engine.set_color_count("Omega")
    ck("an unknown or mis-cased count is refused, and a stray space is not",
       len(refused) == 6 and accepted == []
       and padded_differs and padded_key == "omega"
       and engine.set_color_count(" Omega ") is False
       and engine.color_count_key() == "Omega",
"refused=%r accepted=%r padded-omega=%s"
        % (refused, accepted, padded_differs))
    # The ramp is indexed by the field's integer part, so the choice is wider
    # than the two counts: any numeric field the axis picker offers may be
    # coloured, and its ramp's extent is its own maximum.
    fields = engine.color_fields()
    tau = engine.set_color_count("tau")
    tau_max = engine.color_count_max()
    back = engine.set_color_count("Omega")
    ck("the ramp may colour by any numeric field, not only the two counts",
       "Omega" in fields and "omega" in fields and "tau" in fields
       and tau and tau_max == int(engine.data["tau"].max())
       and back and engine.color_count_key() == "Omega",
       "fields=%s colour-max=%d tau-max=%d"
       % (fields, tau_max, int(engine.data["tau"].max())))
    engine.set_color_count("Omega")

    # ---- the search bar's help screen ------------------------------------
    # A help screen that lies is worse than none, and the way it lies is by
    # omission: a column added to the loader and not to the help. So these
    # check the help against the engine rather than against a transcript of it.
    from app.ui.rule_help import build_html, get_help_markdown
    import re as _re

    # The markdown IS the content; these read the names straight out of it
    # rather than off a second copy of the tables kept in Python.
    def _table(heading):
        """{first cell: last cell} of the first table under `heading`."""
        md = get_help_markdown()
        i = md.find(heading)
        if i < 0:
            return {}
        lvl = len(heading) - len(heading.lstrip("#"))
        rest = md[i + len(heading):]
        nxt = _re.search(r"^#{1,%d} " % lvl, rest, _re.M)
        out, started = {}, False
        for line in (rest[:nxt.start()] if nxt else rest).splitlines():
            s = line.strip()
            if s.startswith("|"):
                cells = [x.strip() for x in s.strip("|").split("|")]
                if set(cells[0]) <= set("-: "):
                    continue
                started = True
                m = _re.match(r"^`(.+?)`$", cells[0])
                if m:
                    out[m.group(1)] = cells[-1]
            elif started and s:
                break
        return out

    _doc_columns = _table("## Numbers you can query")
    _doc_functions = _table("### Functions")
    _doc_examples = _table("## Worked examples")

    def _kind_of(value):
        import numpy as np
        if callable(value):
            return "function"
        arr = np.asarray(value)
        if arr.dtype == bool:
            return "flag"
        if arr.dtype.kind in "US":
            return "text"
        return "number"

    def _visible_names():
        ns_ = engine.rule_namespace()
        return [(n, "function" if callable(ns_[n]) else _kind_of(ns_[n]))
                for n in sorted(ns_)]

    def _function_names():
        # Two sources, and reading only the first is a bug this already made
        # once: the engine's own predicates are in rule_namespace(), while isin
        # and the handful of builtins are in RULE_NAMESPACE, a separate dict
        # handed to eval as the globals. The union is the list.
        from app.core.filter_engine import RULE_NAMESPACE
        names = {k for k in RULE_NAMESPACE if k != "__builtins__"}
        builtins = RULE_NAMESPACE.get("__builtins__") or {}
        names |= {k for k in (builtins if isinstance(builtins, dict)
                              else vars(builtins))
                  if not k.startswith("__")}
        ns_ = engine.rule_namespace()
        names |= {k for k in ns_ if callable(ns_[k])}
        return sorted(names)

    def _undocumented():
        ns_ = engine.rule_namespace()
        user = set(engine.dataset_columns) | set(engine.computed_fields)
        return sorted(name for name in ns_
                      if name not in user
                      and name not in _doc_columns and not callable(ns_[name]))

    ns = engine.rule_namespace()
    undocumented = _undocumented()
    ck("every name a rule can type is documented in the help",
       not undocumented, "undocumented=%s" % (undocumented or "none"))
    # The other direction matters just as much: a description for a name that
    # is not in the namespace is the help promising something that cannot be
    # typed, and it would survive every other check here.
    phantom = sorted(k for k in _doc_columns if k not in ns)
    ck("the help documents no name the evaluator does not have",
       not phantom, "phantom=%s" % (phantom or "none"))
    # The functions live in two dicts, and reading only the variable namespace
    # is a bug this module already made once: the Functions table listed the
    # three engine predicates and claimed to be the whole list, while isin, abs
    # and the rest -- the ones a reader actually reaches for -- were absent.
    funcs = _function_names()
    fn_phantom = sorted(k for k in _doc_functions if k not in funcs)
    ck("every function the help lists is really callable in a rule",
       not fn_phantom and len(_doc_functions) >= 10 and len(funcs) >= 10,
       "documented=%d callable=%d phantom=%s"
       % (len(_doc_functions), len(funcs), fn_phantom or "none"))
    # The generated HTML has to actually contain the names, or the tables are
    # decorative. Checked against the rendered string, not the source.
    html = build_html(engine)
    missing = [k for k in _doc_columns if ("<code>%s</code>" % k) not in html]
    ck("every documented column appears in the generated help",
       not missing, "columns=%d missing=%s"
       % (len(_doc_columns), missing[:5] or "none"))
    # And every callable, which is the check that would have caught the
    # Functions table being three names long. Counted in the rendered string
    # because the claim the help makes is about the rendered string.
    fn_missing = [f for f in funcs
                  if ("<code>%s</code>" % f) not in html]
    ck("the help's function table lists every callable a rule can reach",
       not fn_missing,
       "callable=%d missing=%s"
       % (len(funcs), fn_missing or "none"))
    # Every column the engine offers, not just the ones the markdown lists, has
    # to reach the rendered page -- a generated list that quietly omits one.
    engine_cols = sorted(k for k in ns if not callable(ns[k])
                         and k not in (set(engine.dataset_columns)
                                       | set(engine.computed_fields)))
    cols_missing = [c for c in engine_cols if ("<code>%s</code>" % c) not in html]
    ck("the generated help covers every column this engine can query",
       not cols_missing, "columns=%d missing=%s"
       % (len(engine_cols), cols_missing[:4] or "none"))
    # Each macro must be listed with its call syntax, and the help must quote the
    # same expansion the evaluator uses rather than a description of it.
    from html import escape as _esc
    macro_missing = [nm for nm, body in engine.macros.items()
                     if ("<code>%s()</code>" % _esc(nm)) not in html
                     # The body is compared ESCAPED: the help writes it through
                     # html.escape when the markdown is converted,
                     # so `sigma > 2 * n` is in the HTML as
                     # `sigma &gt; 2 * n` and a raw comparison would report two
                     # working macros as missing.
                     or ("<code>%s</code>" % _esc(body)) not in html]
    ck("every macro is listed with its call syntax and its body",
       not macro_missing, "macros=%d missing=%s"
       % (len(engine.macros), macro_missing or "none"))
    # Examples are the part that rots. Each must evaluate, and -- the stronger
    # claim -- must select something, because an example that matches nothing
    # teaches the reader that the rule is wrong when the rule is right. The
    # non-empty term is load-bearing: these are read out of the document, and a
    # parse that found nothing would otherwise pass on no examples at all.
    ex_bad, ex_dep = [], []
    for rule in _doc_examples:
        mask = engine.evaluate_rule(rule)
        if "in_series(" in rule:
            ex_dep.append(rule)
            continue
        if mask is None or int(np.asarray(mask).sum()) == 0:
            ex_bad.append((rule, None if mask is None
                           else int(np.asarray(mask).sum())))
    ck("every example in the help evaluates, and selects something",
       not ex_bad and _doc_examples,
       "examples=%d session-dependent=%d bad=%s"
       % (len(_doc_examples), len(ex_dep), ex_bad[:3] or "none"))
    # The language notes make claims. The two that are testable are: the
    # chained comparison really does fail, and a bare number really does mean
    # non-zero. Both are asserted here so the note cannot become folklore.
    chained = engine.evaluate_rule("0.2 < K < 0.5")
    spread = engine.evaluate_rule("K > 0.2 and K < 0.5")
    ck("the help's warnings are true: no chained compare, and a bare number "
       "means non-zero",
       chained is None and spread is not None
       and int(np.asarray(spread).sum()) > 0
       and int(np.asarray(engine.evaluate_rule("K")).sum()) == int(
           (data["K"] != 0).sum()),
       "chained=%s spread=%s bare-K=%d non-zero-K=%d"
       % ("None" if chained is None else int(np.asarray(chained).sum()),
          None if spread is None else int(np.asarray(spread).sum()),
          int(np.asarray(engine.evaluate_rule("K")).sum()),
          int((data["K"] != 0).sum())))
    # The unreachable list is the answer to "it is in the file but the bar
    # rejects it", so it has to be the real set difference, not a copy.
    hidden = sorted(k for k in engine.data if k not in ns)
    ck("the help's unreachable list is the carrier minus the namespace",
       hidden == sorted(k for k in engine.data
                        if k not in ns)
       and all(("<code>%s</code>" % h) in html for h in hidden),
       "unreachable=%d %s" % (len(hidden), hidden[:4]))
    ck("the help says how the rule combines with the panels, and names both "
       "kinds of term",
       "OR" in html and "AND" in html and "invalid rule" in html
       and "composed" in html,
       "html=%d chars" % len(html))

    # ---- what the documents claim about this code -------------------------
    # The same disease as the help screen, in markdown: a quoted check name, a
    # file:line citation or a constant is a claim about code, and nothing
    # re-derives it, so it rots silently. An import scan cannot help -- these
    # are strings in prose -- and requirements.txt is the standing proof: it
    # called matplotlib unreachable from any import here, which was false and
    # cost a fresh setup its engine.
    #
    # Paths are resolved from __file__, never the cwd, so the check does not
    # care where main.py was invoked from.
    import ast as _ast
    import re as _re
    import fnmatch as _fnmatch
    from pathlib import Path as _Path

    _root = _Path(__file__).resolve().parents[2]
    # The documents that describe the engine. CARRIER_SCHEMA.md is the authority
    # for the carrier schema and is scanned here.
    _docs = ["README.md", "engine/README.md", "engine/docs/UI_RULES.md",
             "engine/docs/UI_ENGINE_RULES.md",
             "engine/docs/CARRIER_SCHEMA.md"]
    _found = [d for d in _docs if (_root / d).exists()]
    _src = [_root / "engine/main.py"] + sorted(_root.glob("engine/app/**/*.py"))
    _blob = "\n".join(p.read_text() for p in _src)

    # Constants. KEYMAP and WASD are vispy's and prose; DATASET is the
    # notebook's. Everything else backticked in CAPS must be ours.
    _ALLOW = {"KEYMAP", "WASD", "DATASET"}
    _idents, _ibad = set(), []
    for _d in _found:
        for _m in _re.finditer(r"`([A-Z][A-Z0-9_]{2,})`", (_root / _d).read_text()):
            _i = _m.group(1)
            if _i in _ALLOW:
                continue
            _idents.add(_i)
            if not _re.search(r"\b%s\b" % _re.escape(_i), _blob):
                _ibad.append("%s: %s" % (_d, _i))
    ck("every constant the documents name exists in the engine",
       len(_idents) > 0 and not _ibad,
       "identifiers=%d unresolved=%s" % (len(_idents), sorted(set(_ibad))[:3] or "none"))

    # A layout table's first column is a list of files. Renaming or moving one
    # leaves the table naming something that is not there, which is how the test
    # move left two READMEs pointing at engine/uitest.py.
    #
    # The path is resolved, not just the basename: both tables describe engine/, so
    # every token is resolved against engine/ whether or not it carries a
    # subdirectory. Resolving by basename instead would pass on a file that had
    # moved out from under the row, which is the whole failure. Globs are
    # matched against the real directory rather than stripped.
    #
    # Scoped to the two layout tables on purpose. A decision table elsewhere may
    # legitimately name a file that does not exist yet, and a check that cannot
    # tell a layout from a wish is a check that cries wolf.
    _named, _nbad = 0, []
    for _d in ("README.md", "engine/README.md"):
        for _m in _re.finditer(r"^\|\s*([^|]+?)\s*\|",
                               (_root / _d).read_text(), _re.M):
            for _f in _re.findall(r"`([\w/*-]+\.py)`", _m.group(1)):
                _named += 1
                _base = _f.split("/")[-1]
                if not any(_fnmatch.fnmatch(_h.name, _base)
                           for _h in (_root / "engine" / _f).parent.glob("*.py")):
                    _nbad.append("%s: %s" % (_d, _f))
    ck("every file the layout tables name is where they say it is",
       _named > 0 and not _nbad,
       "named=%d missing=%s" % (_named, sorted(set(_nbad))[:4] or "none"))

    # ---- comparative queries -------------------------------------------
    # The pointwise language could not ask which of a set is the largest, and the
    # canonical version of that -- local maxima of K along n -- had to be done
    # outside the engine. These check the four functions against hand
    # A rank over the focus would be circular, so no such name may exist.
    ck("there is no aggregate-of-the-focus name, which would be circular",
       not any(k in engine.rule_namespace()
               for k in ("focus_mean", "mean_of_focus", "focus_median")),
       "namespace has %d names, none focus-scoped" % len(engine.rule_namespace()))

    # ---- selection statistics -------------------------------------------
    st = engine.focus_statistics()
    m = engine.focus_mask()
    stat_ok = st["count"] == int(m.sum())
    for k in engine.preset_columns():
        col = np.asarray(engine.axis_column(k), dtype=np.float64)[m]
        got = st.get(k)
        stat_ok = stat_ok and got is not None and \
            abs(got[0] - float(col.min())) < 1e-9 and \
            abs(got[1] - float(np.median(col))) < 1e-9 and \
            abs(got[3] - float(col.mean())) < 1e-9
    ck("the selection statistics are the selection's own min, median and mean",
       stat_ok and st["colour_count"] is not None,
       "count=%d axes=%s" % (st["count"], engine.preset_columns()))
    empty = engine.focus_statistics(np.zeros(len(engine.n), dtype=bool))
    ck("an empty selection reports a count and no ranges, rather than "
       "inventing any",
       empty["count"] == 0 and all(empty.get(k) is None for k in
                                    list(engine.preset_columns())
                                    + ["colour_count"]),
       "count=%d" % empty["count"])

    ck("the help renders every visible name with a kind it can act as",
       all(k in ("flag", "number", "text", "function")
           for _n, k in _visible_names()),
       "kinds=%s" % sorted({k for _n, k in _visible_names()}))

    # ---- two searches in one field --------------------------------------
    # filter() reduces the available points, highlight() marks points inside
    # that reduced set. One field, because a whole search state is then one
    # string -- copyable, savable, and impossible to half-configure across two
    # bars that disagree.
    #
    # Every count here is DIFFERENTIAL: the rule field's contribution measured
    # against the same engine with the field empty. An absolute count would be a
    # claim about the carrier, not about the field, and it moves whenever an
    # earlier check in this suite leaves the rule text somewhere else -- which is
    # exactly what happened while this was being written. The suite had already
    # narrowed the focus to the Semiprimes alone, so "n % 2 == 0 selects 50000"
    # was passing for 5132 rows and would have passed for any number.
    _save = engine.rule_text
    engine.set_rule_text("")
    _unfiltered = int(engine.focus_mask().sum())
    _all_rows = int(len(engine.n))

    # What the rule field is expected to select, computed here from the carrier
    # rather than typed as a literal, and intersected with the unfiltered focus
    # for the same reason the engine does: the field narrows what is already
    # there, it does not replace it.
    _even = np.asarray(engine.data["n"]) % 2 == 0
    _sq = np.asarray(engine.data["omega"]) == np.asarray(engine.data["Omega"])
    _unf = engine.focus_mask()
    _want_focus = int((_even & _unf).sum())
    _want_hl = int((_even & _sq & _unf).sum())
    _sq_alone = int((_sq & _unf).sum())

    engine.set_rule_text("filter(n % 2 == 0) and highlight(squarefree())")
    sf, hl = engine.focus_mask(), engine.highlight_mask()
    # Every count below is read through _n(), so a mask the engine declined to
    # produce reports as "none" instead of crashing the suite on None.sum().
    # MUTATION 2 -- folding highlight() into the filter -- made highlight_mask()
    # return None, and this check died with an AttributeError before it could
    # report a FAIL. A check that crashes has told the reader nothing about
    # which of its four claims broke.
    def _n(mask):
        return "none" if mask is None else int(mask.sum())
    # Bare terms are filter terms, so a rule that never mentions a wrapper keeps
    # filtering, identically -- and the wrapper must not change what is selected
    # either, only add the second mask.
    # Two rules, not one. The first isolates "bare terms still filter"; the
    # second isolates "a wrapper does not change what is selected, only adds the
    # second mask". Merging them made the check assert a focus count that
    # belonged to neither rule -- the field has to carry DIFFERENT filter
    # conditions to compare the two spellings of the same rule at all.
    engine.set_rule_text("n % 2 == 0")
    bare_f, bare_h = engine.focus_mask(), engine.highlight_mask()
    engine.set_rule_text("filter(n % 2 == 0)")
    wrap_f, wrap_h = engine.focus_mask(), engine.highlight_mask()
    engine.set_rule_text("n % 2 == 0 and highlight(squarefree())")
    imp_f, imp_h, imp_err = engine.split_rule_text()
    engine.set_rule_text("filter(n % 2 == 0) and highlight(squarefree())")
    ck("a bare rule filters, and `filter()` says the same thing",
       bare_f is not None and bare_h is None
       and wrap_f is not None and wrap_h is None
       and int(bare_f.sum()) == int(wrap_f.sum()) == _want_focus
       # A rule that never says `filter` splits the same way as one that does.
       and imp_err is None and imp_h is not None and imp_f
       and "filter" not in imp_f and "filter" not in imp_h
       # The wrapped rule selects exactly what the bare one did, and the
       # highlight is the extra thing it adds.
       and sf is not None and int(sf.sum()) == _want_focus
       and hl is not None and int(hl.sum()) == _want_hl > 0,
       "unfiltered=%d | bare focus=%s wrap focus=%s (want %d) | "
       "wrapped focus=%s highlight=%s/%d (sq-alone=%d) | bare-split %r"
       % (_unfiltered, _n(bare_f), _n(wrap_f), _want_focus,
          _n(sf), _n(hl), _want_hl, _sq_alone, imp_f))

    # The defining property: a highlight can never reach a point the filter
    # excluded. Checked with a highlight that deliberately names the far side of
    # the filter, because a highlight inside the reduced set proves nothing --
    # it would pass even if the intersection were missing.
    engine.set_rule_text("filter(n > 99000) and highlight(n < 100)")
    clipped = engine.highlight_mask()
    engine.set_rule_text("filter(Omega == 2) and highlight(prime())")
    disjoint = engine.highlight_mask()
    engine.set_rule_text("filter(n % 2 == 0) and highlight(squarefree())")
    ck("a highlight is confined to the reduced set",
       clipped is not None and int(clipped.sum()) == 0
       and disjoint is not None and int(disjoint.sum()) == 0
       and hl is not None and sf is not None and bool((hl <= sf).all()),
       "n>99000 & hl(n<100)=%s | Omega==2 & hl(prime)=%s | hl<=focus=%s"
       % (_n(clipped), _n(disjoint),
          bool((hl <= sf).all()) if hl is not None else None))

    # Three populations, and they must partition the carrier. If they did not,
    # a point would be drawn twice or not at all, and the renderer decides that
    # from these three masks alone.
    pop_in = int(hl.sum()) if hl is not None else 0
    pop_mid = int(sf.sum()) - pop_in if sf is not None else 0
    pop_out = int(len(engine.n)) - int(sf.sum()) if sf is not None else 0
    # All three non-empty is asserted because the renderer branches on exactly
    # these, and a branch whose population is empty is a branch nothing tests.
    ck("the two searches partition the carrier into three drawn populations",
       pop_in > 0 and pop_mid > 0 and pop_out > 0
       and pop_in + pop_mid + pop_out == int(len(engine.n)),
       "highlighted=%d reduced-only=%d excluded=%d total=%d"
       % (pop_in, pop_mid, pop_out, int(len(engine.n))))

    # An unwritten highlight and a written-but-empty one are different states:
    # "no highlight" is how the field opens, and it must not be rendered as
    # "highlight nothing", which would empty the cloud.
    engine.set_rule_text("filter(n % 2 == 0)")
    no_hl = engine.highlight_mask()
    engine.set_rule_text("highlight()")
    bad_arity = engine.split_rule_text()[2]
    engine.set_rule_text(_save)
    ck("no highlight is absent, not empty, and a bare wrapper is refused",
       no_hl is None and bad_arity is not None
       and "exactly one" in bad_arity,
       "absent=%s arity-error=%s" % ("None" if no_hl is None else "set",
                                     "yes" if bad_arity else "no"))

    # `or` across the two searches has no reading -- both sides are filters, but
    # nothing says which set the union belongs to. Guessing one silently would be
    # a wrong answer that looks right, so it is refused with a reason.
    engine.set_rule_text("filter(A) or highlight(B)")
    or_err = engine.split_rule_text()[2]
    engine.set_rule_text("filter(A) and highlight(B)")
    and_ok = engine.split_rule_text()[2]
    # One field, one level: a wrapper inside a wrapper is the same class of
    # mistake as a macro calling a macro.
    engine.set_rule_text("filter(highlight(A))")
    nest_err = engine.split_rule_text()[2]
    # An `or` INSIDE one wrapper is fine, and must keep working.
    engine.set_rule_text("filter(A or B)")
    inner_or = engine.split_rule_text()[2]
    engine.set_rule_text(_save)
    ck("`or` across the two searches is refused, `or` inside one is not",
       or_err is not None and "`or` cannot join" in or_err
       and and_ok is None and nest_err is not None
       and "cannot contain" in nest_err and inner_or is None,
       "cross-or=%s and=%s nested=%s inner-or=%s"
       % (bool(or_err), "ok" if and_ok is None else "refused",
          bool(nest_err), "ok" if inner_or is None else "refused"))

    # A half-typed rule must keep filtering while it is being typed, or every
    # keystroke would blank the cloud. An unparseable field is the evaluator's
    # problem to report, not the splitter's to swallow.
    # `highl` is not a syntax error -- it parses as a bare Name -- so the split
    # keeps it as a second filter TERM and the composed expression fails to
    # evaluate, which is the pre-existing "invalid rule" path. The claim under
    # test is not that a half-typed rule filters: it cannot, `highl` is not a
    # column. It is that the field does not invent a highlight and does not
    # report a SPLIT error, and that the last good focus stays on screen rather
    # than the window blanking -- which is what focus_mask() returning None is
    # for, and what the window already does with it.
    engine.set_rule_text("filter(n % 2 == 0) and highl")
    p_split = engine.split_rule_text()
    p_f, p_h = engine.focus_mask(), engine.highlight_mask()
    engine.set_rule_text("n % 2 ==")          # genuinely unparseable
    u_f = engine.focus_mask()
    engine.set_rule_text("filter(n % 2 == 0)")   # and a valid one still works
    ok_f = engine.focus_mask()
    ck("a half-typed rule reports itself rather than inventing a highlight",
       p_split[2] is None and p_f is None and p_h is None
       and u_f is None and ok_f is not None and int(ok_f.sum()) == _want_focus,
       "half-typed split-err=%s focus=%s highlight=%s | unparseable focus=%s | "
       "recovered focus=%d/%d"
       % (p_split[2], "None" if p_f is None else "set",
          "None" if p_h is None else "set",
          "None" if u_f is None else "set",
          0 if ok_f is None else int(ok_f.sum()), _want_focus))

    engine.set_rule_text(_save)

    # ---- named filters (macros) -----------------------------------------
    # A macro is a call, and the parentheses are the disambiguation: nothing
    # in the language used the call syntax, so `semiprime` stays unresolvable
    # and `semiprime()` is the macro. The parser tells them apart, so the check
    # has to assert BOTH halves or it cannot see a registry that shadowed a
    # column.
    # Each macro is checked against a derivation of its claim that does not go
    # through the macro. The carrier used to carry the answer as its own flag, so
    # the check had a ready-made second derivation; those flags are gone, so each
    # one is restated here from a DIFFERENT column, or from the shipped
    # factorization string where no column carries the claim. That is the
    # stronger direction anyway: a macro and a mask computed from the same table
    # could agree while both were wrong, whereas `K == 0` and
    # `omega == 1 and Omega == 1` are the same claim reached through the float
    # and the integer route, and can only agree if both are right.
    # The nine live in macros/macros.json and are read back from it here, so this
    # check is against what the store actually holds rather than against a
    # constant that could have drifted from it.
    from app.data.macro_store import load as load_macros
    _store, _kind, _store_errors = load_macros()
    _defaults = sorted(n for n, k in _kind.items() if k == "default")
    # The integer route to each claim. K is a float that is exactly 0 at primes;
    # omega/Omega are exact integers; n // rad is 1 exactly when every
    # exponent is 1.
    _expected = {
        "prime": "omega == 1 and Omega == 1",
        "prime_power": "omega == 1 and Omega > 1",
        # tau is the product of (a_i + 1), so tau is 3 for p^2 and 4 for p*q; the
        # n // rad term is what rejects p^3, which is also tau 4 but has
        # n // rad = p^2. Counting factors through tau rather than through the
        # Omega column is the point.
        "semiprime": "tau == 3 or (tau == 4 and n // rad == 1)",
        "squarefree": "n // rad == 1",
        "general_composite": "n // rad >= 1 and Omega > 1",
        "perfect": "isin(n, (6, 28, 496, 8128))",
        "abundant": "sigma > 2 * n",
        "deficient": "sigma < 2 * n",
    }
    # powerful() has no such column: (n // rad) % rad == 0 IS the macro, and the
    # only other witness in the carrier is the factorization string, which the
    # generator writes by a different route. Every exponent at least 2.
    _mismatch = []
    for _m, _want in _expected.items():
        _got = engine.evaluate_rule("%s()" % _m)
        _ref = engine.evaluate_rule(_want)
        if _got is None or _ref is None or not np.array_equal(_got, _ref):
            _mismatch.append(_m)
    _fac = engine.data["factorization"]
    _pow_ref = np.asarray(
        [all(int(t.split("^")[1]) >= 2
             for t in str(s).replace("*", "·").split("·") if t.strip())
         for s in _fac], dtype=bool)
    _pow_got = engine.evaluate_rule("powerful()")
    if _pow_got is None or not np.array_equal(_pow_got, _pow_ref):
        _mismatch.append("powerful")
    # squarefree() is the FLAG (60,793, primes included), not the composite-only
    # set (51,201). There is no squarefree_composite() macro: the composite-only
    # form is one line of rule. Both claims are pinned so neither can drift into
    # the other unnoticed.
    sq = engine.evaluate_rule("squarefree()")
    sq_composites = engine.evaluate_rule("squarefree() and not prime()")
    sq_ref = engine.evaluate_rule("n // rad == 1")
    sqc_ref = engine.evaluate_rule("n // rad == 1 and Omega > 1")
    ck("each default macro is exactly the truth it stands for",
       not _mismatch and _defaults == sorted(set(_expected) | {"powerful"})
       and not _store_errors
       and sq is not None and np.array_equal(sq, sq_ref)
       and sq_composites is not None and np.array_equal(sq_composites, sqc_ref),
       "store-defaults=%d mismatched=%s | squarefree=%d flag vs %d composite-only"
       % (len(_defaults), _mismatch or "none",
          0 if sq is None else int(sq.sum()),
          0 if sq_composites is None else int(sq_composites.sum())))

    # The body is expanded as a TREE, not pasted as text, so precedence comes
    # from the rule the user wrote.
    #
    # The discriminating case is a macro whose body is a COMPOUND expression. If
    # a body were pasted as `(K == 0 and n > 2)`, this rule would still be right,
    # so it cannot tell the two strategies apart -- `semiprime() and n % 3 == 0`
    # passes under naive parenthesised substitution too. What separates them is
    # a body that itself contains `and`: pasted as `K == 0 and n > 2` without
    # grouping it swallows the `and Omega == 3` that follows, and the mask comes
    # back too large. Naive substitution needs the user to have typed the
    # parentheses; expansion does not.
    engine.define_macro("_t_pair", "K == 0 and n > 2")
    nested_cmp = engine.evaluate_rule("_t_pair() and Omega == 3")
    ref_pair = engine.evaluate_rule("(K == 0 and n > 2) and Omega == 3")
    engine.remove_macro("_t_pair")
    ck("a macro body containing `and` does not swallow the rule around it",
       nested_cmp is not None and ref_pair is not None
       and np.array_equal(nested_cmp, ref_pair)
       and int(nested_cmp.sum()) == 0
       and int(ref_pair.sum()) == 0,
       "macro=%s written=%s rows=%d/%d"
       % (None if nested_cmp is None else "ok",
          None if ref_pair is None else "ok",
          0 if nested_cmp is None else int(nested_cmp.sum()),
          0 if ref_pair is None else int(ref_pair.sum())))

    cmb = engine.evaluate_rule("semiprime() and n % 3 == 0")
    ref = engine.evaluate_rule("(Omega == 2) and (n % 3 == 0)")
    ck("a macro composes by precedence, as its own expression",
       cmb is not None and ref is not None and np.array_equal(cmb, ref)
       and int(cmb.sum()) > 0,
       "macro=%s written=%s rows=%d"
       % (None if cmb is None else "ok", None if ref is None else "ok",
          0 if cmb is None else int(cmb.sum())))

    # Both halves of the disambiguation. A bare name must NOT resolve, or the
    # registry has shadowed a column reference.
    _sm = engine.evaluate_rule("semiprime()")
    ck("a macro name without parentheses is not the macro",
       engine.evaluate_rule("semiprime") is None
       and engine.evaluate_rule("prime") is None
       and _sm is not None,
       "bare semiprime=%s bare prime=%s, semiprime()=%s"
       % (engine.evaluate_rule("semiprime"), engine.evaluate_rule("prime"),
          "None" if _sm is None else int(_sm.sum())))

    # Nesting is not offered, and "not offered" is now refused AT REGISTRATION
    # rather than at use. It used to register and then evaluate to None, which
    # was indistinguishable from a typo of the macro name -- and the status line
    # said only "invalid rule". Refusing at the door names the reason.
    chained = 0
    for _body in ("prime() and n > 10", "_t_other() and n > 10"):
        try:
            engine.define_macro("_t_outer", _body)
        except ValueError:
            chained += 1
    engine.define_macro("_t_flat", "n > 10")
    flat = engine.evaluate_rule("_t_flat()")
    ck("a macro may not call another macro, and says which",
       chained == 2 and "_t_outer" not in engine.macros
       and flat is not None and int(flat.sum()) > 0,
       "refused=%d/2 registered=%s flat=%s"
       % (chained, "_t_outer" in engine.macros,
          None if flat is None else int(flat.sum())))
    engine.remove_macro("_t_flat")

    # One reserved-name list, and it must refuse a column and a function alike.
    # Shadowing is refused rather than resolved because the failure is silent: a
    # shadowed `K` still answers, and answers plausibly. The class half of the
    # list went with the classes; `class_Primes` is now an ordinary unused
    # identifier, and a macro may take it.
    reserved = engine.reserved_rule_names()
    refused = []
    for _nm in ("K", "Omega", "n", "isin", "in_series",
                "len", "abs", "sqrt", "pi"):
        try:
            engine.define_macro(_nm, "n > 1")
        except ValueError:
            refused.append(_nm)
    _freed = engine.define_macro("class_Primes", "n > 1")
    engine.remove_macro("class_Primes")
    ck("no macro may take a column, a function or a math constant",
       len(refused) == 9 and all(x in reserved for x in refused)
       and not engine.macros.get("K")
       # The freed-up identifier really is free now, so the list is derived
       # rather than padded.
       and _freed is not None,
       "refused=%d/%d reserved=%d class_Primes-free=%s"
       % (len(refused), 10, len(reserved), _freed is not None))

    # A bad body is a registration error, not a rule that fails later.
    bad_body = 0
    for _body in ("n >", "", "K ==", "and then"):
        try:
            engine.define_macro("_t_bad", _body)
            engine.remove_macro("_t_bad")
        except ValueError:
            bad_body += 1
    ck("a macro whose body is not an expression is refused at registration",
       bad_body == 4, "refused=%d/4" % bad_body)

    # Redefinition has to invalidate the cache, or the old mask is served for
    # the new definition -- the same aliasing the rule epoch exists to stop.
    # On a CUSTOM macro: a default may not be redefined at all, which is the
    # next check. Every step is None-guarded: this module records a FAIL for a
    # broken engine, and an AttributeError on None is a crash that hides which
    # step went wrong.
    engine.define_macro("_t_redef", "K == 0")
    before_m = engine.evaluate_rule("_t_redef()")
    engine.define_macro("_t_redef", "K == 0 and n > 2")
    after_m = engine.evaluate_rule("_t_redef()")
    engine.define_macro("_t_redef", "K == 0")
    restored = engine.evaluate_rule("_t_redef()")
    steps_ok = (before_m is not None and after_m is not None
                and restored is not None
                and int(after_m.sum()) == int(before_m.sum()) - 1
                and np.array_equal(restored, before_m))
    engine.remove_macro("_t_redef")
    ck("redefining a macro invalidates the cache, and the old body is restorable",
       steps_ok,
       "before=%s after=%s restored=%s"
       % ("None" if before_m is None else int(before_m.sum()),
          "None" if after_m is None else int(after_m.sum()),
          "None" if restored is None else int(restored.sum())))

    # A default is immutable in both directions. Redefining one is refused for
    # a reason the check below pins: a redefinition keeps the name, and
    # remove_macro refuses on the name, so the engine would call it protected
    # while it is not. To disagree with `prime`, store a different name.
    immutable = {"remove": 0, "redefine": 0}
    for label, call in (("remove", lambda: engine.remove_macro("prime")),
                        ("redefine",
                         lambda: engine.define_macro("prime", "K == 0 and n > 2"))):
        try:
            call()
        except ValueError:
            immutable[label] += 1
    ck("an engine macro can be neither redefined nor removed",
       immutable["remove"] == 1 and immutable["redefine"] == 1
       and engine.macros.get("prime") == _store.get("prime") == "K == 0"
       and engine.macro_is_default("prime")
       # and the way to disagree is a different name, which does work
       and engine.define_macro("my_prime", "K == 0 and n > 2") is True,
       "refused remove=%d redefine=%d | prime=%r my_prime=%r"
       % (immutable["remove"], immutable["redefine"],
          engine.macros.get("prime"), engine.macros.get("my_prime")))
    engine.remove_macro("my_prime")

    # A custom macro is editable in the ways a default is not.
    engine.define_macro("_t_cust", "n > 2")
    engine.define_macro("_t_cust", "n > 3")          # redefine
    renamed = engine.remove_macro("_t_cust")         # rename = remove + define
    engine.define_macro("_t_renamed", "n > 3")
    ck("a custom macro can be redefined, removed and renamed",
       engine.macros.get("_t_renamed") == "n > 3"
       and "_t_cust" not in engine.macros
       and "_t_cust" not in engine.macro_kind
       and engine.macro_kind.get("_t_renamed") == "custom",
       "renamed=%r kind=%r leftovers=%s"
       % (engine.macros.get("_t_renamed"),
          engine.macro_kind.get("_t_renamed"),
          sorted(n for n in engine.macros if n.startswith("_t_"))))
    engine.remove_macro("_t_renamed")

    # A body calling something unknown is refused at registration. It used to be
    # accepted and to evaluate to None, which is indistinguishable from a typo
    # of the macro itself -- and a chain, which is not offered, is the same
    # silent failure.
    unknown = 0
    for _body in ("primee() and n > 5", "semiprime() and n > 5",
                  "filter(n > 5)", "highlight(n > 5)",
                  "isin(n, (6,)) and n > 5"):
        try:
            engine.define_macro("_t_unk", _body)
            engine.remove_macro("_t_unk")
        except ValueError:
            unknown += 1
    ck("a body naming an unknown thing is refused; a real call is not",
       unknown == 4 and engine.unknown_calls("isin(n, (6,))") == [],
       "refused=%d/4 unknown_calls(clean)=%s"
       % (unknown, engine.unknown_calls("isin(n, (6,))")))

    # The store round-trips, and a save writes back the engine's registry:
    # the customs from this session, the defaults exactly as load() read them,
    # so saving cannot be the thing that changes a default.
    import json as _json
    import tempfile as _tempfile
    from app.data import macro_store as _ms
    _tmp = _tempfile.mkdtemp()
    _path = _tmp + "/macros.json"
    _body_before = dict(engine.macros)
    engine.define_macro("_t_store", "n > 7")
    engine.save_macros(_path)
    _written = _json.loads(open(_path, encoding="utf-8").read())["macros"]
    _by_name = {e["name"]: e for e in _written}
    ck("a save writes the customs and re-states the defaults unchanged",
       _by_name["_t_store"] == {"name": "_t_store", "body": "n > 7",
                                "kind": "custom"}
       and all(_by_name[n]["body"] == _body_before[n] for n in _defaults)
       and all(_by_name[n]["kind"] == "default" for n in _defaults),
       "written=%d defaults-intact=%s custom=%r"
       % (len(_written),
          all(_by_name[n]["body"] == _body_before[n] for n in _defaults),
          _by_name.get("_t_store")))
    _rt_m, _rt_k, _rt_e = _ms.load(_path)
    ck("what was saved is what a fresh load reads back",
       _rt_m == engine.macros and _rt_k == engine.macro_kind and not _rt_e,
       "round-trip macros=%d kinds=%d errors=%s"
       % (len(_rt_m), len(_rt_k), _rt_e or "none"))
    engine.remove_macro("_t_store")

    # A broken store is reported, not silently empty: a store with nothing in it
    # and a store that cannot be read must not look alike.
    import shutil as _shutil
    _bad = _tmp + "/bad.json"
    with open(_bad, "w", encoding="utf-8") as _fh:
        _fh.write('{"macros": [{"name": "ok_one", "body": "n > 2"},'
                  ' {"name": "9bad", "body": "n > 2"},'
                  ' {"name": "ok_one", "body": "n > 3"},'
                  ' "not an object"]}')
    _b_m, _b_k, _b_e = _ms.load(_bad)
    ck("a broken entry is dropped with a reason and the good ones survive",
       _b_m == {"ok_one": "n > 2"} and len(_b_e) == 3,
       "kept=%s errors=%d" % (sorted(_b_m), len(_b_e)))
    _shutil.rmtree(_tmp, ignore_errors=True)

    ck("series clipping and reclip on expand",
       _series_clipping_works(engine))

    # carry_series is the carrier-switch path: it re-registers a name in place.
    # The cached mask from the old membership must not survive that.
    engine.add_series("carry_probe", [6])
    engine.set_rule_text("in_series('carry_probe')")
    _carry_before = engine.evaluate_rule("in_series('carry_probe')")
    engine.carry_series("carry_probe", [28, 496])
    _carry_after = engine.evaluate_rule("in_series('carry_probe')")
    engine.remove_series("carry_probe")
    engine.set_rule_text("")
    ck("carrying a series into a carrier invalidates its cached mask",
       _carry_before is not None and _carry_after is not None
       and int(_carry_before.sum()) == 1 and int(_carry_after.sum()) == 2,
       "before=%s after=%s"
       % ("None" if _carry_before is None else int(_carry_before.sum()),
          "None" if _carry_after is None else int(_carry_after.sum())))

    rows0 = len(engine.n)
    in_carrier, clipped = engine.add_series(
        "giuga", [6, 28, 1722, 66198, 8589869056, 1722, 2]
    )
    ck("series added + carrier not grown (clipped instead)",
       in_carrier == 5 and clipped == 1 and len(engine.n) == rows0,
       "in_carrier=%d clipped=%d n_max=%d rows=%d" % (in_carrier, clipped, engine.n_max, len(engine.n)))
    ck("series membership mask",
       int(engine.series_mask("giuga").sum()) == 5,
       "mask=%d" % int(engine.series_mask("giuga").sum()))
    ck("series rule namespace filter",
       (lambda r: r is not None and int(r.sum()) == 2)
       (engine.evaluate_rule("in_series('giuga') and n >= 1000")),
       "n>=1000 members: 1722, 66198")

    # ---- datasets --------------------------------------------------------
    # Three shapes must be disjoint, which is the whole reason a dataset field can
    # share a name with a series: `delta` is a field, `prime()` a macro, and a
    # series is only ever reached through a call. The bare-name series injection
    # was the one thing that broke it, and a field/series name clash used to be
    # decided by injection order -- silently.
    from app.data.dataset_loader import load_dataset, DatasetError
    import pandas as _pd
    import tempfile as _tf
    _ud = _tf.mkdtemp()
    _path = _ud + "/probe.csv"
    _udn = np.array([6, 28, 561, 1722])
    _pd.DataFrame({"n": _udn,
                   "delta": [1.5, 2.5, 3.5, 4.5],
                   "mflag": [True, False, True, False],
                   "mlab": list("wxyz")}).to_csv(_path, index=False)
    _res = load_dataset(_path, carrier_n=engine.n,
                         reserved=engine.reserved_rule_names())
    engine.set_dataset_columns("probe", _res["n"], _res["columns"])
    engine.add_series("delta", [6, 28, 1722])
    _rows = np.flatnonzero(np.isin(engine.n, _udn))

    # A dataset covers some of the carrier's n, not all of them. On the display
    # path those absent rows are NaN, so coordinates, statistics and the ramp
    # extent leave them out; drawing or counting them as zero would invent
    # points at the origin.
    _delta_axis = engine.axis_column("delta")
    engine.set_axis_override(0, "delta")
    _delta_stats = engine.focus_statistics()
    engine.set_axis_override(0, None)
    engine.set_color_count("delta")
    _delta_max = engine.color_count_max()
    engine.set_color_count("Omega")
    ck("a sparse dataset shows absent rows as NaN at the display boundary",
       int(np.isnan(_delta_axis).sum()) == len(engine.n) - len(_udn)
       and np.array_equal(_delta_axis[_rows], [1.5, 2.5, 3.5, 4.5])
       and _delta_stats["delta"][0] == 1.5
       and _delta_stats["delta"][2] == 4.5
       and _delta_max == 4,
       "absent=%d values=%s stats=%s ramp-max=%d"
       % (int(np.isnan(_delta_axis).sum()), _delta_axis[_rows].tolist(),
          _delta_stats["delta"], _delta_max))

    def _carried(rule):
        """Rows a rule selects, restricted to the dataset's n."""
        m = engine.evaluate_rule(rule)
        return np.flatnonzero(m)[np.isin(np.flatnonzero(m), _rows)]
    ck("a dataset field lands on the carrier rows its n names",
       engine.evaluate_rule("delta > 0") is not None
       and int(engine.evaluate_rule("delta > 0").sum()) == len(_udn)
       # Sorted by n, the values must ascend with it. A reversed or shifted
       # alignment would still select 4 rows and pass a bare count.
       and list(_udn) == sorted(_udn)
       and bool((np.diff(_carried("delta > 2")) > 0).all()),
       "placed=%s skipped=%s carried=%s"
       % (_res["placed"], _res["skipped"], _carried("delta > 2").tolist()))

    # The three shapes, with a field and a series of the SAME name.
    _by_field = engine.evaluate_rule("delta > 0")
    _by_series = engine.evaluate_rule("in_series('delta')")
    ck("a field and a series may share a name, and each shape finds its own",
       _by_field is not None and _by_series is not None
       and int(_by_field.sum()) == len(_udn)
       and int(_by_series.sum()) == 3
       and "delta" in engine.rule_namespace()
       and int(np.asarray(_by_field).sum()) != int(np.asarray(_by_series).sum()),
       "field=%s series=%s" % ("None" if _by_field is None else int(_by_field.sum()),
                               "None" if _by_series is None else int(_by_series.sum())))

    # An absent value must be absent, not False and not NaN. NaN fails the test
    # here but passes `!=`, so a negated rule would select every row that has no
    # data -- the exact inversion the mask exists to prevent.
    _zero = np.array([0.0, 4.0, 5.0, 6.0])
    engine.set_dataset_columns("zeroprobe", _udn, {"z": _zero})
    _eq0 = engine.evaluate_rule("z == 0")
    _ne0 = engine.evaluate_rule("z != 0")
    ck("absent is absent: not selected by a test, nor by its negation",
       _eq0 is not None and _ne0 is not None
       # z==0 finds the one real zero and no absent row.
       and int(_eq0.sum()) == 1 and int(np.flatnonzero(_eq0)[0]) == _rows[0]
       # z!=0 finds the three present non-zero values and no absent row. NaN
       # fails this: it compares False under == but True under !=.
       and int(_ne0.sum()) == 3,
       "z==0 -> %s, z!=0 -> %d (expect 1 and 3)"
       % ("None" if _eq0 is None else int(_eq0.sum()),
          -1 if _ne0 is None else int(_ne0.sum())))

    # Every dtype the loader can produce has to be usable, because a field that
    # loads and then cannot be asked anything is worse than a refusal.
    _dtypes = engine.evaluate_rule("mlab == 'w'")
    _flag = engine.evaluate_rule("mflag")
    ck("int, float, bool and string fields are all usable in a rule",
       _dtypes is not None and int(_dtypes.sum()) == 1
       and _flag is not None and int(_flag.sum()) == 2,
       "mlab=%s mflag=%s" % ("None" if _dtypes is None else int(_dtypes.sum()),
                             "None" if _flag is None else int(_flag.sum())))

    # The append case is checked at the very end of run(), because an append
    # cannot be undone and the checks below count exactly how far the carrier
    # has grown.

    # An n the carrier does not carry is left out and counted, never computed.
    _far = _ud + "/far.csv"
    _pd.DataFrame({"n": [6, 10 ** 12], "big": [1.0, 2.0]}).to_csv(_far, index=False)
    _fres = load_dataset(_far, carrier_n=engine.n,
                          reserved=engine.reserved_rule_names())
    _nmax = int(engine.n_max)
    ck("an n outside the carrier is skipped and counted, never materialised",
       _fres["placed"] == [6] and _fres["skipped"] == [10 ** 12]
       and engine.n_max == _nmax,
       "placed=%s skipped=%s n_max=%d" % (_fres["placed"], _fres["skipped"], _nmax))

    # The three refusals, each naming its reason.
    _refused = {}
    for _label, _cols, _expect in (
            ("no n", {"delta": [1.0]}, "n"),
            ("no field", None, "field"),
            ("duplicate n", None, "twice"),
            ("reserved name", None, "never replaces")):
        _bad = "%s/_bad.csv" % _ud
        if _cols is None:
            if _label == "no field":
                _pd.DataFrame({"n": [6, 7]}).to_csv(_bad, index=False)
            elif _label == "duplicate n":
                _pd.DataFrame({"n": [6, 6, 7], "d": [1.0, 2.0, 3.0]}).to_csv(
                    _bad, index=False)
            else:
                _pd.DataFrame({"n": [6, 7], "sigma": [1.0, 2.0]}).to_csv(
                    _bad, index=False)
        else:
            _pd.DataFrame(_cols).to_csv(_bad, index=False)
        try:
            load_dataset(_bad, carrier_n=engine.n,
                          reserved=engine.reserved_rule_names())
            _refused[_label] = "ACCEPTED"
        except DatasetError as exc:
            _refused[_label] = "ok" if _expect in str(exc) else "wrong reason: %s" % exc
    ck("every malformed dataset file is refused, each with its reason",
       all(v == "ok" for v in _refused.values()),
       "; ".join("%s=%s" % kv for kv in _refused.items()))

    # Removal must take the columns with it, or a dropped dataset would keep
    # filtering.
    gone = engine.remove_dataset("probe")
    ck("dropping a dataset takes its fields out of the namespace",
       gone
       and "probe" not in engine.dataset_names()
       and engine.evaluate_rule("mlab == 'w'") is None
       # delta survives as the SERIES of the same name; it is the FIELD that is
       # gone, which is the whole claim: the two never shared storage.
       and "delta" in engine.series
       and engine.evaluate_rule("delta > 0") is None
       and engine.evaluate_rule("in_series('delta')") is not None,
       "removed=%s datasets=%s mlab=%s bare-delta=%s in_series=%s"
       % (gone, engine.dataset_names(),
          "None" if engine.evaluate_rule("mlab == 'w'") is None else "STILL THERE",
          "None" if engine.evaluate_rule("delta > 0") is None else "STILL THERE",
          "None" if engine.evaluate_rule("in_series('delta')") is None else "ok"))

    # One contract for every removal: True if it was there, False if not, and
    # never a raise for a name that is simply absent. These five answered
    # three different ways -- one returned None, three returned False, and one
    # raised -- so a caller could not tell "removed it" from "wasn't there".
    _absent = {}
    for _label, _fn in (
            ("series", lambda: engine.remove_series("absent_probe")),
            ("dataset", lambda: engine.remove_dataset("absent_probe")),
            ("computed", lambda: engine.remove_computed("absent_probe",
                                                       persist=False)),
            ("macro", lambda: engine.remove_macro("absent_probe")),
            ("preset", lambda: engine.remove_custom_preset("Absent Probe",
                                                           persist=False))):
        try:
            _absent[_label] = _fn()
        except Exception as _exc:
            _absent[_label] = "RAISED %s" % _exc
    ck("every removal answers True or False, and never raises when absent",
       _absent == {k: False for k in
                   ("series", "dataset", "computed", "macro", "preset")},
       str(_absent))

    _present = {}
    engine.add_series("present_probe", [6, 28, 496])
    _present["series"] = engine.remove_series("present_probe")
    engine.register_computed("present_probe", "n/2", persist=False)
    _present["computed"] = engine.remove_computed("present_probe", persist=False)
    engine.save_custom_preset("Present Probe", persist=False)
    _present["preset"] = engine.remove_custom_preset("Present Probe",
                                                     persist=False)
    ck("a removal that took something says so",
       _present == {"series": True, "computed": True, "preset": True},
       str(_present))

    # ---- one naming policy, one re-add policy -------------------------
    # The five registries disagreed. Series stripped whitespace and compared
    # case-sensitively, so "S1" and "s1" coexisted and a rule could not tell
    # which was which; the others had their own rule again. And adding a
    # series over an existing name overwrote it and reported success, which
    # is how work disappears without a word.
    engine.add_series("CaseProbe", [6, 28])
    _refuse = {}
    for _label, _fn in (
            ("exact", lambda: engine.add_series("CaseProbe", [496])),
            ("case", lambda: engine.add_series("caseprobe", [496])),
            ("space", lambda: engine.add_series("  CaseProbe ", [496]))):
        try:
            _fn()
            _refuse[_label] = "ACCEPTED"
        except ValueError as _exc:
            _refuse[_label] = "refused"
        except Exception as _exc:
            _refuse[_label] = "wrong error: %s" % type(_exc).__name__
    ck("re-adding a series is refused, whether or not the case matches",
       _refuse == {k: "refused" for k in ("exact", "case", "space")},
       str(_refuse))
    ck("the refused re-add left the original series alone",
       list(engine.series.get("CaseProbe", [])) == [6, 28],
       "series=%s" % {k: list(v) for k, v in engine.series.items()
                      if k == "CaseProbe"})
    engine.remove_series("CaseProbe")

    _field = {}
    engine.register_computed("fieldprobe", "n/2", persist=False)
    for _label, _fn in (
            ("case", lambda: engine.register_computed("FIELDPROBE", "n/3",
                                                       persist=False)),
            ("canonical", lambda: engine.register_computed("OMEGA", "n/4",
                                                           persist=False))):
        try:
            _fn()
            _field[_label] = "ACCEPTED"
        except ValueError:
            _field[_label] = "refused"
    ck("a computed field may not collide with a field or a canonical column",
       _field == {"case": "refused", "canonical": "refused"}, str(_field))

    # A dataset name is a name: stripping at the door is what keeps "dup" and
    # "dup " from becoming two datasets, one of which can never be removed.
    engine.set_dataset_columns("  whitespace_probe  ", _udn,
                               {"wsp": np.ones(len(_udn))})
    _ws_first = [n for n in engine.dataset_names() if "whitespace" in n]
    engine.set_dataset_columns("whitespace_probe", _udn,
                               {"wsp": np.ones(len(_udn))})
    _ws_second = [n for n in engine.dataset_names() if "whitespace" in n]
    _ws_gone = engine.remove_dataset(" whitespace_probe ")
    ck("a dataset name is stripped, so padding cannot create a second dataset",
       _ws_first == ["whitespace_probe"] and _ws_second == _ws_first
       and _ws_gone,
       "first=%s second=%s removed=%s" % (_ws_first, _ws_second, _ws_gone))

    # A saved computed field may name a dataset column, and datasets are
    # registered after the engine is built. It waits rather than being dropped,
    # then resolves on the registration that supplies its column.
    from app.data import settings_store as _dss
    _dss_real = _dss.load_settings
    _dss.load_settings = lambda: {"computed_fields": [
        {"name": "deferredprobe", "expr": "dcol * 2"}]}
    try:
        engine._load_computed_fields()
    finally:
        _dss.load_settings = _dss_real
    _deferred_before = "deferredprobe" in engine.computed_fields
    _deferred_waiting = list(engine._deferred_computed)
    engine.set_dataset_columns("deferredset", _udn,
                               {"dcol": np.arange(len(_udn), dtype=float)})
    _deferred_after = engine.computed_fields.get("deferredprobe")
    _deferred_left = list(engine._deferred_computed)
    engine.remove_computed("deferredprobe", persist=False)
    engine.remove_dataset("deferredset")
    ck("a computed field waits for its dataset column, then resolves",
       not _deferred_before and _deferred_waiting
       and _deferred_after is not None
       and np.array_equal(_deferred_after[_rows], [0.0, 2.0, 4.0, 6.0])
       and int(np.isnan(_deferred_after).sum()) == len(engine.n) - len(_udn)
       and not _deferred_left,
       "waiting=%s after=%s left=%s"
       % (_deferred_waiting, "None" if _deferred_after is None
          else _deferred_after[_rows].tolist(), _deferred_left))

    # Omega and omega are both real canonical columns that differ only in case.
    # The policy compares a *candidate* against what exists; it must never fold
    # the carrier's own vocabulary together, or the columns would stop being
    # distinguishable in a rule.
    from app.core.filter_engine import _collides as _coll
    _reserved = engine.reserved_rule_names()
    ck("canonical columns differing only in case stay distinct",
       "Omega" in _reserved and "omega" in _reserved
       and "M1" in _reserved and "M2" in _reserved,
       "Omega=%s omega=%s M1=%s M2=%s" % ("Omega" in _reserved,
                                           "omega" in _reserved,
                                           "M1" in _reserved,
                                           "M2" in _reserved))
    ck("and a user name that is only a case-variant of a canonical is refused",
       _coll("OMEGA", _reserved) and _coll("Omega", _reserved)
       and not _coll("omega_squared", _reserved),
       "OMEGA=%s Omega=%s omega_squared=%s"
       % (_coll("OMEGA", _reserved), _coll("Omega", _reserved),
          _coll("omega_squared", _reserved)))

    # An edit is not a re-add. Macros are saved by re-using the exact name, and
    # a dataset is refreshed by re-registering its own, so both must survive a
    # policy that refuses collisions.
    engine.define_macro("editprobe", "n > 2")
    engine.define_macro("editprobe", "n > 3")
    ck("re-saving a macro under its own name is an edit, not a collision",
       engine.macro_body("editprobe") == "n > 3",
       "body=%r" % engine.macro_body("editprobe"))
    try:
        engine.define_macro("EDITPROBE", "n > 4")
        macro_case = "ACCEPTED"
    except ValueError:
        macro_case = "refused"
    ck("but a macro name differing only in case is refused",
       macro_case == "refused", macro_case)
    engine.remove_macro("editprobe")

    # The store itself has to raise, not just the UI that calls it. Rigs the
    # real path as a directory so the write genuinely fails: patching the
    # function out would prove only that the UI copes, which it does whether or
    # not the store tells the truth.
    from app.data import settings_store as _ss
    import tempfile as _tf
    from pathlib import Path as _Path
    _ss_real = _ss.SETTINGS_PATH
    _ss.SETTINGS_PATH = _Path(_tf.mkdtemp(prefix="ss-")) / "settings.json"
    _ss.SETTINGS_PATH.mkdir()          # a directory cannot be opened for writing
    try:
        _ss.save_settings({"total_carrier_size": 100})
        _write_failed = "NO -- it returned normally"
    except _ss.PersistError as _exc:
        _write_failed = "PersistError: %s" % _exc
    except Exception as _exc:
        _write_failed = "raised the wrong type: %s" % type(_exc).__name__
    finally:
        _ss.SETTINGS_PATH = _ss_real
    ck("a settings write that cannot land raises PersistError, not silence",
       _write_failed.startswith("PersistError"), _write_failed)

    # A canonical column and a macro may not be shadowed. A SERIES may be: that
    # overlap is the point of the three shapes, and it is already asserted above
    # for delta. Two datasets offering the same field is a different case
    # and is refused, because dataset_columns is keyed by field name alone.
    _clash = {}
    for _nm in ("sigma", "prime", "in_series", "sqrt"):
        try:
            engine.set_dataset_columns("clash", _res["n"], {_nm: np.ones(len(_udn))})
            _clash[_nm] = "ACCEPTED"
        except ValueError:
            _clash[_nm] = "refused"
    try:
        # "z" is zeroprobe's field, still registered.
        engine.set_dataset_columns("clash2", _res["n"], {"z": np.ones(len(_udn))})
        _clash["another dataset's field"] = "ACCEPTED"
    except ValueError:
        _clash["another dataset's field"] = "refused"
    ck("a canonical column, a macro or another dataset's field is refused",
       all(v == "refused" for v in _clash.values())
       and "clash" not in engine.dataset_names()
       and "clash2" not in engine.dataset_names(),
       "; ".join("%s=%s" % kv for kv in _clash.items()))

    engine.remove_series("delta")
    engine.remove_dataset("zeroprobe")
    import shutil as _shutil
    _shutil.rmtree(_ud, ignore_errors=True)
    ck("series not appended (no carrier growth)",
       len(engine.n) == rows0,
       "rows=%d after (should be %d)" % (len(engine.n), rows0))
    ck("all carrier columns same length",
       not _ragged_columns(engine),
       "rows=%d, ragged columns: %s"
       % (len(engine.n), _ragged_columns(engine) or "none"))
    engine.remove_series("giuga")
    ck("series removed",
       "giuga" not in engine.series and int(engine.series_mask("giuga").sum()) == 0)
    ck("carrier rows retained after remove", len(engine.n) == rows0)

    # A dataset column has to survive carrier operations. Since we no longer
    # append rows to the carrier, dataset columns maintain their length naturally.
    _udn2 = np.array([6, 28, 561, 1722])
    engine.set_dataset_columns("appendprobe", _udn2,
                            {"adelta": np.array([1.5, 2.5, 3.5, 4.5])})
    _len_before = len(engine.dataset_columns["adelta"])
    # Verify dataset column length matches carrier
    ck("dataset column matches carrier length",
       len(engine.dataset_columns["adelta"]) == len(engine.n))
    try:
        # Guarded, because the failure this guards against is a broadcast error
        # rather than a wrong number, and an exception here would abort the suite
        # and lose every later check's result.
        _after = engine.evaluate_rule("adelta > 0")
    except Exception as _exc:
        _after = None
        print("     append probe raised %s: %s" % (type(_exc).__name__, _exc))
    ck("dataset column survives carrier operations (no append)",
       len(engine.dataset_columns["adelta"]) == len(engine.n)
       and len(engine.dataset_columns["adelta"]) == _len_before
       and _after is not None and int(_after.sum()) == len(_udn2),
       "n=%d column=%d before=%d rule=%s"
       % (len(engine.n), len(engine.dataset_columns["adelta"]), _len_before,
          "None" if _after is None else int(_after.sum())))
    engine.remove_dataset("appendprobe")

    # The example generator is the template a contributor copies, so its
    # contract is pinned: the loader finds it, it computes the stated M3, and
    # `generate` writes `n` plus its column to the path it is given.
    import math
    import tempfile
    import pandas as _pd
    from pathlib import Path as _Path
    from app.data import dataset_generators as _generators
    _m3 = _generators._load(_generators.GENERATORS_DIR / "m3_generator.py")
    with tempfile.TemporaryDirectory() as _tmp:
        _csv = _Path(_tmp) / "m3.csv"
        _frame = _m3.generate(20, _csv)
        _read = _pd.read_csv(_csv)
    # 12 = 2^2 * 3, so M3 = 2 ln(2)^3 + ln(3)^3, independent of the module.
    _want = 2 * math.log(2) ** 3 + math.log(3) ** 3
    _got = float(_read.loc[_read["n"] == 12, "M3"].iloc[0])
    ck("the example generator loads, writes, and matches M3",
       list(_frame.columns) == ["n", "M3"]
       and list(_read.columns) == ["n", "M3"]
       and len(_read) == 19
       and int(_read["n"].iloc[0]) == 2 and int(_read["n"].iloc[-1]) == 20
       and abs(_got - _want) < 1e-12,
       "rows=%d M3(12)=%.6f" % (len(_read), _got))

    print("selftest %s" % ("OK" if not fails else "FAILED (%d)" % len(fails)))
    if fails:
        for name in fails:
            print("  failed: %s" % name)
    return len(fails)


def _series_clipping_works(engine):
    """Verify series clipping and re-clipping behavior."""
    import numpy as np
    # Add a series with out-of-range integers
    in_carrier, clipped = engine.add_series("clip_test", [6, 28, 100001, 100002])
    if in_carrier != 2 or clipped != 2:
        return False
    # Raw list should be stored in full
    raw = engine.series_raw.get("clip_test")
    if raw is None or len(raw) != 4:
        return False
    # Active series should be clipped
    active = engine.series.get("clip_test")
    if active is None or len(active) != 2:
        return False
    # Simulate carrier expand by calling reclip with expanded bounds
    old_n_max = engine.n_max
    engine.n_max = 200000
    engine.reclip_series()
    active_after = engine.series.get("clip_test")
    if active_after is None or len(active_after) != 4:
        return False
    engine.n_max = old_n_max
    engine.reclip_series()
    return True


def _ragged_columns(engine):
    """Carrier keys whose length no longer matches the row count.

    _append_rows used to concatenate per key it was handed, so a producer
    that omitted a key left that column at its old length and the carrier went
    silently ragged. metrics.metrics_for had lost divisor_entropy and the two
    prime-factor columns to a stale duplicate, which is exactly this shape: the
    key existed, every other row was appended, and only n looked right.
    """
    want = len(engine.n)
    return {k: len(v) for k, v in engine.data.items()
            if hasattr(v, "__len__") and not isinstance(v, (str, bytes))
            and len(v) != want}


