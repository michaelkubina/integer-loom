"""Third logarithmic moment (skewness) dataset generator.

The third moment of the log-prime distribution of n = prod p_i^{e_i}:

    M3(n) = sum_i e_i * (ln p_i)^3

where p_i runs over the prime factors WITH MULTIPLICITY (the exponent e_i
weights each ln p_i), the same convention the carrier's M1 = sum e_i ln p_i and
M2 = sum e_i (ln p_i)^2 already use. It measures the asymmetry (skew) of an
integer's prime diet in log-space.

Column `M3` is not a carrier column (only M1 and M2 are), so it is free to take
as a dataset field and becomes directly usable in a rule.

Columns: `n`, `M3`. Floats only, because a string column is never eligible as
an axis coordinate -- the convention for every dataset generator here.

Usage:
    python engine/data/datasets/m3_generator.py [--out PATH] [--max N]
    python engine/data/datasets/m3_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

# engine/app/data, where build_spf and factor_exps live. parents[2] is engine/.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import build_spf, factor_exps


M3_COLUMNS = ["n", "M3"]


def third_log_moment(exps):
    """M3(n) = sum e_i (ln p_i)^3 for a factorization [(prime, exponent), ...]."""
    return sum(a * math.log(p) ** 3 for p, a in exps)


def trial_factor(n):
    """Watch independent factorization by trial division, for the selftest."""
    out = []
    d = 2
    while d * d <= n:
        if n % d == 0:
            a = 0
            while n % d == 0:
                n //= d
                a += 1
            out.append((d, a))
        d += 1 if d == 2 else 2
    if n > 1:
        out.append((n, 1))
    return out


def selftest(max_n=4000):
    """Check M3 against hand-worked values and an independent factorization."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-46s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    # Hand-worked pins: 2 -> (ln2)^3; 12 = 2^2*3; 1000 = 2^3*5^3.
    pins = {2: math.log(2) ** 3,
            12: 2 * math.log(2) ** 3 + math.log(3) ** 3,
            1000: 3 * math.log(2) ** 3 + 3 * math.log(5) ** 3}
    bad = [n for n, g in pins.items()
           if abs(third_log_moment(factor_exps(n, spf)) - g) > 1e-12]
    check("hand pins (2,12,1000)", not bad, "mismatch at %s" % bad)

    # The whole range against an independent trial-division factorization.
    worst = 0.0
    for n in range(2, max_n + 1):
        ref = sum(a * math.log(p) ** 3 for p, a in trial_factor(n))
        worst = max(worst, abs(third_log_moment(factor_exps(n, spf)) - ref))
    check("matches an independent factorization",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))
    return "M3 selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_m3(max_n, out_path):
    """Write the M3 dataset for n = 2..max_n."""
    spf = build_spf(max_n)
    rows = [{"n": n, "M3": third_log_moment(factor_exps(n, spf))}
            for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=M3_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Third logarithmic moment (skewness) generator")
    ap.add_argument("--out", default="m3.csv", help="output CSV path")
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
    df = generate_m3(args.max, args.out)
    print("wrote %s (%d rows x %d cols)" % (args.out, len(df), len(M3_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
