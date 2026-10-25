"""Prime-diet spread S(n) dataset generator.

    S(n) = ln( Omega(n) / ((largest_prime_factor - smallest_prime_factor) + 1) + 1 )

Omega(n) is the total number of prime factors with multiplicity, and the
denominator is the prime-factor spread (largest minus smallest) plus one, which
is always >= 1 so the argument of the logarithm is well defined.

Every prime scores ln 2 (Omega = 1, lpf = spf, so the inner fraction is 1).
The value grows with Omega and shrinks as the primes spread apart.

Column: `S`. Not a carrier column and no function/macro takes it, so it is free
to use directly in a rule.

Columns: `n`, `S`. Floats only, because a string column is never eligible as an
axis coordinate -- the convention for every dataset generator here.

Usage:
    python engine/data/datasets/s_spread_generator.py [--out PATH] [--max N]
    python engine/data/datasets/s_spread_generator.py --selftest [--max N]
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


S_COLUMNS = ["n", "S"]


def s_spread(exps):
    """S(n) for a factorization [(prime, exponent), ...]."""
    omega = sum(a for _p, a in exps)
    spf, lpf = exps[0][0], exps[-1][0]
    return math.log(omega / ((lpf - spf) + 1) + 1)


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
    """Check S against hand-worked values and an independent factorization."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-46s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    # Hand-worked pins: every prime is ln2; 4=2^2 spreads 0 with Omega 2 -> ln3;
    # 6=2*3 spreads 1 with Omega 2 -> ln2; 12=2^2*3 spreads 1 with Omega 3 -> ln2.5.
    pins = {2: math.log(2), 4: math.log(3), 6: math.log(2),
            7: math.log(2), 12: math.log(2.5)}
    bad = [n for n, g in pins.items()
           if abs(s_spread(factor_exps(n, spf)) - g) > 1e-12]
    check("hand pins (2,4,6,7,12)", not bad, "mismatch at %s" % bad)

    # Every prime (single factor, exponent 1) scores exactly ln 2 across the range.
    worst = 0.0
    for n in range(2, max_n + 1):
        e = factor_exps(n, spf)
        if len(e) == 1 and e[0][1] == 1:
            worst = max(worst, abs(s_spread(e) - math.log(2)))
    check("every prime == ln 2", worst < 1e-12, "max deviation: %.3e" % worst)

    # The whole range against an independent trial-division factorization.
    worst = 0.0
    for n in range(2, max_n + 1):
        ref = s_spread(trial_factor(n))
        worst = max(worst, abs(s_spread(factor_exps(n, spf)) - ref))
    check("matches an independent factorization",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))
    return "S spread selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_s_spread(max_n, out_path):
    """Write the S(n) dataset for n = 2..max_n."""
    spf = build_spf(max_n)
    rows = [{"n": n, "S": s_spread(factor_exps(n, spf))}
            for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=S_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Prime-diet spread S(n) = ln(Omega/(lpf-spf+1) + 1)")
    ap.add_argument("--out", default="s_spread.csv", help="output CSV path")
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
    df = generate_s_spread(args.max, args.out)
    print("wrote %s (%d rows x %d cols)" % (args.out, len(df), len(S_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
