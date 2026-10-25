"""Deformation Tax dataset generator for the Integer Loom engine.

For a composite n with prime factors p_1..p_K, the Deformation Tax is the
population variance of the log-prime distribution:

    S(n) = (1/K) * sum_{i=1..K} (ln p_i - mu_ln_p)^2,   mu = (1/K) sum ln p_i

It measures the geometric spread of an integer's prime diet: S is 0 for a number
built from one prime and grows as the factors separate in log-space.

CONVENTION: p_i runs over the prime factors WITH MULTIPLICITY -- the prime
factors of 12 are 2, 2, 3 -- so K = Omega(n) and not omega(n). This is what
"its factors" means in the definition, and it is what makes an exponent change
the answer: 2*3 and 2^2*3 are not the same diet. The distinct-prime variant
would read 2^2*3 as 2*3, and is not what is written here.

Consequences of the formula, not special cases: a prime (K = 1) and a prime
power both score exactly 0, and so does n = 1, which has no factors at all.

Columns: `n`, `tax`. Floats only, because a string column is never eligible as
an axis coordinate -- the convention for every dataset generator here.

Usage:
    python engine/data/datasets/tax_generator.py [--out PATH] [--max N]
    python engine/data/datasets/tax_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# engine/app/data, where build_spf and factor_exps live. parents[2] is engine/;
# the prefix trick beats a relative import so this also runs as a plain script.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import build_spf, factor_exps


TAX_COLUMNS = ["n", "tax"]


def deformation_tax(exps):
    """S(n) for a factorization given as [(prime, exponent), ...]."""
    if len(exps) < 2:
        # One distinct prime (or none): the spread is exactly zero. Returned
        # rather than computed, because the mean of K identical floats is that
        # float only up to a rounding, and `tax == 0` in a rule has to be
        # exactly true for every prime power, not true to within an ulp.
        return 0.0
    # A factor repeated a times contributes a copies of its log, so both the
    # mean and the spread are weighted by the exponent.
    logs = [math.log(p) for p, a in exps for _ in range(a)]
    k = len(logs)
    mu = sum(logs) / k
    return sum((x - mu) ** 2 for x in logs) / k


def trial_factor(n):
    """Watch independent factorization by trial division, for the selftest.

    Written separately from factor_exps so the two paths can be compared: the
    sieve and this loop sharing a bug would agree with each other and still be
    wrong, and one of them would be invisible.
    """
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
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-40s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    # Closed forms, worked by hand rather than taken from the implementation,
    # for the two cases where the multiplicity convention is load-bearing.
    d32 = math.log(3) - math.log(2)
    check("S(6) = (ln3-ln2)^2/4",
          abs(deformation_tax([(2, 1), (3, 1)]) - d32 ** 2 / 4) < 1e-12,
          "%.12f" % deformation_tax([(2, 1), (3, 1)]))
    # 432 = 2^4 * 3^3: four ln2 and three ln3, K = 7. The mean sits at ln2 +
    # 3d/7, the four and the three contribute 36d^2/49 and 48d^2/49, and the
    # total 84d^2/49 divides by 7 to leave 12d^2/49.
    check("S(432) = 12/49*(ln3-ln2)^2",
          abs(deformation_tax([(2, 4), (3, 3)]) - 12 * d32 ** 2 / 49) < 1e-12,
          "%.12f" % deformation_tax([(2, 4), (3, 3)]))

    # Zero exactly where the factors are all one prime.
    check("a prime scores 0", deformation_tax([(2, 1)]) == 0.0)
    check("a prime power scores 0", deformation_tax([(7, 5)]) == 0.0)
    bad = [n for n in range(2, max_n + 1)
           if (deformation_tax(factor_exps(n, spf)) == 0.0)
           != (len(trial_factor(n)) == 1)]
    check("S(n) == 0 exactly for prime powers (omega == 1)", not bad,
          "violations=%d" % len(bad))

    # The whole range against an independent factorization and an independent
    # variance routine (statistics.pvariance, dividing by N as the formula does).
    worst = 0.0
    for n in range(2, max_n + 1):
        multiset = [p for p, a in trial_factor(n) for _ in range(a)]
        ref = statistics.pvariance([math.log(p) for p in multiset]) if multiset else 0.0
        worst = max(worst, abs(deformation_tax(factor_exps(n, spf)) - ref))
    check("matches an independent factorization and pvariance",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))
    return "deformation tax selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_tax(max_n, out_path):
    """Write the tax dataset for n = 2..max_n."""
    spf = build_spf(max_n)
    rows = [{"n": n, "tax": deformation_tax(factor_exps(n, spf))}
            for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=TAX_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deformation Tax dataset generator")
    ap.add_argument("--out", default="tax.csv", help="output CSV path")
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

    df = generate_tax(args.max, args.out)
    print("wrote %s (%d rows x %d cols)" % (args.out, len(df), len(TAX_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
