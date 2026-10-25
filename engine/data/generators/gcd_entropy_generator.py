"""GCD-defect weight entropy / concentration dataset generator.

For the normalized weights

    w_k = (gcd(n,k)-1)^2 / sum_{j=1}^{n-1} (gcd(n,j)-1)^2,   1 <= k < n

define the effective support (Shannon entropy) and the concentration
(Herfindahl / collision probability)

    H(n) = - sum_k w_k ln w_k
    C(n) =   sum_k w_k^2

DEFINED ONLY FOR COMPOSITE n. The denominator is sum (gcd(n,k)-1)^2, and for a
prime every gcd(n,k) with k < n is 1, so it is exactly 0 for every prime (n = 2
included) -- not only n = 2. Rows for primes are therefore absent (missing), as
the dataset convention forbids inventing a value.

Both are evaluated in O(tau(n)) from the divisors m > 1 of n, using
c_g = phi(n/g) and summing over m = n/g:

    S2 = sum_{m|n,m>1} (n/m - 1)^2 phi(m)
    S4 = sum_{m|n,m>1} (n/m - 1)^4 phi(m)
    T  = sum_{m|n,m>1} (n/m - 1)^2 ln((n/m - 1)^2) phi(m)

    H = ln(S2) - T/S2,    C = S4 / S2^2

Columns: `n`, `H`, `C`. Floats only, because a string column is never eligible
as an axis coordinate -- the convention for every dataset generator here.

Usage:
    python engine/data/datasets/gcd_entropy_generator.py [--out PATH] [--max N]
    python engine/data/datasets/gcd_entropy_generator.py --selftest [--max N]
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


GCD_ENTROPY_COLUMNS = ["n", "H", "C"]


def divisor_phi_pairs(exps):
    """Every divisor m of n paired with phi(m), from [(prime, exponent), ...]."""
    pairs = [(1, 1)]
    for p, a in exps:
        new = []
        for m, ph in pairs:
            new.append((m, ph))
            pe, phi_pe = 1, 1
            for e in range(1, a + 1):
                pe *= p
                phi_pe = (p - 1) if e == 1 else phi_pe * p
                new.append((m * pe, ph * phi_pe))
        pairs = new
    return pairs


def weight_moments(n, exps):
    """(S2, S4, T) over the gcd-defect weights; S2 == 0 iff n is prime."""
    s2 = s4 = t_sum = 0.0
    for m, ph in divisor_phi_pairs(exps):
        if m == 1:
            continue
        t = n // m - 1
        if t == 0:
            continue
        tt = t * t
        s2 += tt * ph
        s4 += tt * tt * ph
        t_sum += tt * math.log(tt) * ph
    return s2, s4, t_sum


def entropy_concentration(n, exps):
    """(H, C), or None when the weights are undefined (prime n)."""
    s2, s4, t_sum = weight_moments(n, exps)
    if s2 == 0:
        return None
    return math.log(s2) - t_sum / s2, s4 / (s2 * s2)


def _is_prime(n):
    return n > 1 and all(n % d for d in range(2, math.isqrt(n) + 1))


def selftest(max_n=4000):
    """Check the closed form against the direct weight sweep."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-46s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    def direct(n):
        a = [(math.gcd(n, k) - 1) ** 2 for k in range(1, n)]
        s2 = sum(a)
        if s2 == 0:
            return None
        w = [x / s2 for x in a]
        h = -sum(x * math.log(x) for x in w if x > 0)
        c = sum(x * x for x in w)
        return h, c

    # Hand pins: 4 has one nonzero position (single w=1 -> H=0, C=1); 6 is
    # w = (0,1,4,1,0)/6; 12 is stated from the divisor form and checked direct.
    pins = {4: (0.0, 1.0),
            6: (math.log(6) - (2 / 3) * math.log(4), 0.5),
            12: direct(12)}
    bad = [n for n, (h, c) in pins.items()
           if abs(entropy_concentration(n, factor_exps(n, spf))[0] - h) > 1e-12
           or abs(entropy_concentration(n, factor_exps(n, spf))[1] - c) > 1e-12]
    check("hand pins (4,6,12)", not bad, "mismatch at %s" % bad)

    # Undefined exactly at primes: S2 == 0 iff n is prime.
    bad = [n for n in range(2, max_n + 1)
           if (weight_moments(n, factor_exps(n, spf))[0] == 0) != _is_prime(n)]
    check("undefined exactly at primes", not bad, "violations=%d" % len(bad))

    # The whole range against the direct O(n) gcd sweep (composites only).
    worst = 0.0
    for n in range(2, max_n + 1):
        ref = direct(n)
        if ref is None:
            continue
        h, c = entropy_concentration(n, factor_exps(n, spf))
        worst = max(worst, abs(h - ref[0]), abs(c - ref[1]))
    check("matches the direct weight sweep",
          worst < 1e-12, "max deviation over composites <= %d: %.3e"
          % (max_n, worst))
    return "gcd entropy selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_gcd_entropy(max_n, out_path):
    """Write H(n), C(n) for composite n in 2..max_n (primes omitted)."""
    spf = build_spf(max_n)
    rows = []
    for n in range(2, max_n + 1):
        res = entropy_concentration(n, factor_exps(n, spf))
        if res is not None:
            rows.append({"n": n, "H": res[0], "C": res[1]})
    df = pd.DataFrame(rows, columns=GCD_ENTROPY_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="GCD-defect weight entropy H(n) and concentration C(n)")
    ap.add_argument("--out", default="gcd_entropy.csv",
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
    df = generate_gcd_entropy(args.max, args.out)
    print("wrote %s (%d rows x %d cols)"
          % (args.out, len(df), len(GCD_ENTROPY_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
