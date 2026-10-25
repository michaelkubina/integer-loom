"""Balanced Divisor Deficit and Totient Radical Ratio dataset generator.

Two invariants over an integer's own divisors and over the divisors of its
totient:

    A_bal(n) = 1 - 2 ln d / ln n,   d = largest divisor of n with d <= sqrt(n)

    rho_phi(n) = ln(max{p : p | phi(n)}) / ln phi(n)

A_bal locates the divisor closest to sqrt(n) on a log scale: 1 at a prime (the
only divisor below sqrt(n) is 1, so ln d = 0), 0 at a perfect square (d = sqrt n
cancels the definition exactly), and strictly between otherwise.

rho_phi measures how concentrated the prime content of phi(n) is: 1 when phi(n)
is a prime power (one prime carries it), smaller as a large prime sits beside
others. Base case n = 2: phi(2) = 1 has no prime factors, and is defined as 0.

Columns: `n`, `abal`, `rho_phi`. Floats only, because a string column is never
eligible as an axis coordinate -- the convention for every dataset generator
here.

Usage:
    python engine/data/datasets/bal_rho_generator.py [--out PATH] [--max N]
    python engine/data/datasets/bal_rho_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

# engine/app/data, where build_spf, factor_exps and divisors_from_exps live.
# parents[2] is engine/; the prefix trick beats a relative import so this also
# runs as a plain script.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import build_spf, divisors_from_exps, factor_exps


BAL_RHO_COLUMNS = ["n", "abal", "rho_phi"]


def phi_from_exps(exps):
    """Euler's totient from a factorization [(prime, exponent), ...]."""
    phi = 1
    for p, a in exps:
        phi *= p ** (a - 1) * (p - 1)
    return phi


def balanced_deficit(n, exps):
    """A_bal(n): the log-distance of the divisor nearest sqrt(n)."""
    d = max(x for x in divisors_from_exps(exps) if x * x <= n)
    return 1.0 - 2.0 * math.log(d) / math.log(n)


def radical_ratio(n, exps, spf):
    """rho_phi(n): largest-prime concentration of phi(n), 0 at n = 2."""
    phi = phi_from_exps(exps)
    if phi <= 1:
        return 0.0
    largest = factor_exps(phi, spf)[-1][0]
    return math.log(largest) / math.log(phi)


def bal_rho_row(n, spf):
    exps = factor_exps(n, spf)
    return {"n": n,
            "abal": balanced_deficit(n, exps),
            "rho_phi": radical_ratio(n, exps, spf)}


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
    """Check both formulas against hand-worked values and a separate path."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-44s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    def abal_ref(n):
        # Largest divisor <= sqrt(n), found without the divisor sieve.
        d = 1
        for i in range(math.isqrt(n), 0, -1):
            if n % i == 0:
                d = i
                break
        return 1.0 - 2.0 * math.log(d) / math.log(n)

    def rho_ref(n):
        phi = 1
        for p, a in trial_factor(n):
            phi *= p ** (a - 1) * (p - 1)
        if phi <= 1:
            return 0.0
        largest = trial_factor(phi)[-1][0]
        return math.log(largest) / math.log(phi)

    # Hand-worked pins: 4 and 9 are squares (0); 8 fails the square by 1/3; a
    # prime is the ceiling 1. rho_phi is 1 on a totient that is a lone prime,
    # 0 at n = 2, and ln p / ln phi otherwise.
    abal_pins = {2: 1.0, 4: 0.0, 6: 1 - 2 * math.log(2) / math.log(6),
                 8: 1 / 3, 9: 0.0, 12: 1 - 2 * math.log(3) / math.log(12)}
    bad = [n for n, g in abal_pins.items()
           if abs(balanced_deficit(n, factor_exps(n, spf)) - g) > 1e-12]
    check("A_bal hand pins (2,4,6,8,9,12)", not bad, "mismatch at %s" % bad)

    rho_pins = {2: 0.0, 6: 1.0, 12: 0.5, 7: math.log(3) / math.log(6),
                9: math.log(3) / math.log(6), 30: 1 / 3}
    bad = [n for n, g in rho_pins.items()
           if abs(radical_ratio(n, factor_exps(n, spf), spf) - g) > 1e-12]
    check("rho_phi hand pins (2,6,7,9,12,30)", not bad, "mismatch at %s" % bad)

    # The whole range against the independent divisor walk and trial division.
    wa = wr = 0.0
    for n in range(2, max_n + 1):
        exps = factor_exps(n, spf)
        wa = max(wa, abs(balanced_deficit(n, exps) - abal_ref(n)))
        wr = max(wr, abs(radical_ratio(n, exps, spf) - rho_ref(n)))
    check("A_bal matches an independent divisor walk",
          wa < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, wa))
    check("rho_phi matches an independent factorization",
          wr < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, wr))
    return "bal/rho selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_bal_rho(max_n, out_path):
    """Write the A_bal / rho_phi dataset for n = 2..max_n."""
    spf = build_spf(max_n)
    rows = [bal_rho_row(n, spf) for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=BAL_RHO_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Balanced Divisor Deficit / Totient Radical Ratio generator")
    ap.add_argument("--out", default="bal_rho.csv",
                    help="output CSV path")
    ap.add_argument("--max", type=int, default=100000,
                    help="exhaustive range end (n = 2..N)")
    ap.add_argument("--selftest", action="store_true",
                    help="check the formulas against hand-worked values")
    args = ap.parse_args(argv)

    if args.max < 2:
        ap.error("--max must be >= 2")

    if args.selftest:
        msg, ok = selftest(min(args.max, 4000))
        print(msg)
        return 0 if ok else 1

    df = generate_bal_rho(args.max, args.out)
    print("wrote %s (%d rows x %d cols)"
          % (args.out, len(df), len(BAL_RHO_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
