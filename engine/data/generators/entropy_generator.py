"""Un-normalized divisor entropy dataset generator.

Over an integer n with divisors d and sigma(n) = sum_{d|n} d, the divisor-mass
probabilities

    p_d = d / sigma(n),        sum_{d|n} p_d = 1

define a Shannon entropy (nats)

    H(n) = - sum_{d|n} p_d * ln p_d

This is the "entropy of a natural number" (Minculete & Pozna, c. 2023) measuring
the arithmetic disorder / dispersion of an integer's divisor mass. It is exactly
the numerator the carrier already exposes as `divisor_entropy`, which is divided
by ln(tau(n)) to normalize it into [0,1]: here nothing is divided out, so the raw
quantity grows with the number of divisors.

Column `divisor_entropy_raw` is deliberately NOT `divisor_entropy` -- that name
belongs to the carrier's normalized column and would be refused as a reserved
field at load.

Columns: `n`, `divisor_entropy_raw`. Floats only, because a string column is
never eligible as an axis coordinate -- the convention for every dataset
generator here.

Usage:
    python engine/data/datasets/entropy_generator.py [--out PATH] [--max N]
    python engine/data/datasets/entropy_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

# engine/app/data, where build_spf, factor_exps, divisors_from_exps and the
# normalized divisor_entropy live. parents[2] is engine/.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import (build_spf, divisors_from_exps, factor_exps,
                               divisor_entropy)


ENTROPY_COLUMNS = ["n", "divisor_entropy_raw"]


def raw_divisor_entropy(ds, sigma):
    """H(n) = -sum p_d ln p_d for p_d = d/sigma. Un-normalized (nats)."""
    h = 0.0
    for d in ds:
        q = d / sigma
        h -= q * math.log(q)
    return h


def entropy_row(n, spf):
    exps = factor_exps(n, spf)
    ds = divisors_from_exps(exps)
    return {"n": n, "divisor_entropy_raw": raw_divisor_entropy(ds, sum(ds))}


def trial_divisors(n):
    """Independent divisor list by trial division, for the selftest."""
    ds = []
    d = 1
    while d * d <= n:
        if n % d == 0:
            ds.append(d)
            if d * d != n:
                ds.append(n // d)
        d += 1
    return sorted(ds)


def selftest(max_n=4000):
    """Check H against hand-worked values, an independent path and ln(tau)."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-46s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    # Hand-worked from p_d = d/sigma. 2: sigma=3; 4: sigma=7; 6: sigma=12.
    def pin(ds):
        s = sum(ds)
        return -sum((d / s) * math.log(d / s) for d in ds)
    pins = {2: pin([1, 2]), 4: pin([1, 2, 4]), 6: pin([1, 2, 3, 6]),
            12: pin([1, 2, 3, 4, 6, 12])}
    bad = []
    for n, g in pins.items():
        ds = divisors_from_exps(factor_exps(n, spf))
        if abs(raw_divisor_entropy(ds, sum(ds)) - g) > 1e-12:
            bad.append(n)
    check("hand pins (2,4,6,12)", not bad, "mismatch at %s" % bad)

    # The whole range: the sieve path the generator uses, against an independent
    # trial-division divisor/sigma sweep. Both branches are fully independent.
    worst = 0.0
    for n in range(2, max_n + 1):
        ds = trial_divisors(n)
        s = sum(ds)
        ref = -sum((d / s) * math.log(d / s) for d in ds)
        worst = max(worst, abs(entropy_row(n, spf)["divisor_entropy_raw"] - ref))
    check("matches an independent trial-division path",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))

    # Exactly the un-normalized form of the carrier's column: raw = norm * ln tau.
    worst = 0.0
    for n in range(2, max_n + 1):
        exps = factor_exps(n, spf)
        ds = divisors_from_exps(exps)
        s = sum(ds)
        norm = divisor_entropy(ds, s)
        worst = max(worst, abs(raw_divisor_entropy(ds, s) - norm * math.log(len(ds))))
    check("raw == carrier's normalized * ln(tau)",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))
    return "divisor entropy selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_entropy(max_n, out_path):
    """Write the un-normalized divisor entropy for n = 2..max_n."""
    spf = build_spf(max_n)
    rows = [entropy_row(n, spf) for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=ENTROPY_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Un-normalized divisor entropy (entropy of a natural number)")
    ap.add_argument("--out", default="entropy.csv", help="output CSV path")
    ap.add_argument("--max", type=int, default=100000,
                    help="exhaustive range end (n = 2..N)")
    ap.add_argument("--selftest", action="store_true",
                    help="check the formula against hand-worked values")
    args = ap.parse_args(argv)

    if args.max < 2:
        ap.error("--max must be >= 2")
    if args.selftest:
        msg, ok = selftest(min(args.max, 4000))
        print(msg)
        return 0 if ok else 1
    df = generate_entropy(args.max, args.out)
    print("wrote %s (%d rows x %d cols)"
          % (args.out, len(df), len(ENTROPY_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
