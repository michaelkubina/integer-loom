"""Fast-Track GCD Profile curvature dataset generator.

The fast-track GCD profile of n is the set S(n) = {2} U {odd k : 3 <= k <= n/2}.
For each k in the profile we take g = gcd(n,k), accumulate s(n) = sum (g-1)^2,
and normalize it two ways:

    K_quad(n) = s(n) / n^2                    (quadratic bound, D1 = n^2)
    K_lin(n)  = s(n) / (n * |S(n)|)           (linear domain, D2 = n * |S|)

A prime has s(n) = 0 (its only nontrivial profile partner is k=2, and gcd = 1),
so both curvatures sit at a floor of 0; composites rise above it.

s(n) is evaluated exactly and in O(tau(n)^2) by decomposing over the odd
divisors of n and counting coprime odd residues with the Mobius function, rather
than the O(n) gcd sweep the naive profile walks. The two agree to the integer.

Columns: `n`, `k_quad`, `k_lin`. Floats only, because a string column is never
eligible as an axis coordinate -- the convention for every dataset generator
here.

Usage:
    python engine/data/datasets/fast_track_generator.py [--out PATH] [--max N]
    python engine/data/datasets/fast_track_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

# engine/app/data, where build_spf and factor_exps live.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import build_spf, factor_exps


FAST_TRACK_COLUMNS = ["n", "k_quad", "k_lin"]


def _expand(factors):
    """Every divisor of a factorization [(prime, exponent), ...]."""
    ds = [1]
    for p, a in factors:
        base = list(ds)
        pe = 1
        for _ in range(a):
            pe *= p
            ds += [d * pe for d in base]
    return ds


def profile_sum(n, exps):
    """s(n) = sum_{k in S(n)} (gcd(n,k)-1)^2, by the divisor/Mobius form.

    The k=2 term is (gcd(n,2)-1)^2 = 1 if n is even, else 0. The odd terms are
    regrouped by g = gcd(n,k) (necessarily odd): for each odd divisor g of n,
    the coprime odd residues j = k/g <= (n/2)/g are counted with
    sum_{d | odd(n/g)} mu(d) * ((Y//d + 1) // 2), Y = (n//2)//g.
    """
    M = n // 2
    s = 1 if n % 2 == 0 else 0
    odd = [(p, a) for p, a in exps if p != 2]
    all_odd = _expand(odd)
    # Squarefree odd divisors with their Mobius value; the rest contribute 0.
    sf = [(1, 1)]
    for p, _a in odd:
        sf = sf + [(d * p, -mu) for d, mu in sf]
    for g in all_odd:
        Y = M // g
        if Y == 0:
            continue
        ng = n // g
        c = 0
        for d, mu in sf:
            if ng % d == 0:
                c += mu * (((Y // d) + 1) // 2)
        s += (g - 1) * (g - 1) * c
    return s


def fast_track_row(n, exps):
    s = profile_sum(n, exps)
    m = n // 2
    s_len = (m + 1) // 2
    return {"n": n,
            "k_quad": s / (n * n),
            "k_lin": s / (n * s_len)}


def selftest(max_n=4000):
    """Check the closed form against the direct gcd sweep and hand pins."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-44s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    def naive_row(n):
        s = sum((math.gcd(n, k) - 1) ** 2
                for k in [2] + list(range(3, (n // 2) + 1, 2)))
        s_len = ((n // 2) + 1) // 2
        return s / (n * n), s / (n * s_len)

    # Hand-worked pins: n=2 and 4 reduce to the lone k=2 term; n=6, 12 and 30
    # walk the profile; an odd prime floors both curvatures at 0.
    pins = {2: (1 / 4, 1 / 2), 4: (1 / 16, 1 / 4), 6: (5 / 36, 5 / 12),
            7: (0.0, 0.0), 12: (5 / 144, 5 / 36), 30: (221 / 900, 221 / 240)}
    bad = [n for n, (q, l) in pins.items()
           if abs(fast_track_row(n, factor_exps(n, spf))["k_quad"] - q) > 1e-12
           or abs(fast_track_row(n, factor_exps(n, spf))["k_lin"] - l) > 1e-12]
    check("hand pins (2,4,6,7,12,30)", not bad, "mismatch at %s" % bad)

    # The whole range against the direct O(n) gcd sweep the formula replaces.
    worst = 0.0
    for n in range(2, max_n + 1):
        q, l = naive_row(n)
        r = fast_track_row(n, factor_exps(n, spf))
        worst = max(worst, abs(r["k_quad"] - q), abs(r["k_lin"] - l))
    check("matches the direct gcd sweep over the range",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))
    return "fast-track selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_fast_track(max_n, out_path):
    """Write the fast-track curvature dataset for n = 2..max_n."""
    spf = build_spf(max_n)
    rows = [fast_track_row(n, factor_exps(n, spf)) for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=FAST_TRACK_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Fast-Track GCD Profile curvature (K_quad, K_lin)")
    ap.add_argument("--out", default="fast_track.csv",
                    help="output CSV path")
    ap.add_argument("--max", type=int, default=100000,
                    help="exhaustive range end (n = 2..N)")
    ap.add_argument("--selftest", action="store_true",
                    help="check the formulas against the direct sweep")
    args = ap.parse_args(argv)

    if args.max < 2:
        ap.error("--max must be >= 2")
    if args.selftest:
        msg, ok = selftest(min(args.max, 4000))
        print(msg)
        return 0 if ok else 1
    df = generate_fast_track(args.max, args.out)
    print("wrote %s (%d rows x %d cols)"
          % (args.out, len(df), len(FAST_TRACK_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
