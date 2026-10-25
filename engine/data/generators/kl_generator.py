"""True Normalized LCM Defect dataset generator for the Integer Loom engine.

The LCM-sum identity (Broughan) gives, for the divisors of n,

    L_sum(n)   = (n/2) * (1 + sum_{d|n} d*phi(d))
    L_prime(n) = (n^3 - n^2 + 2n) / 2      the value L_sum takes on a prime

The True Normalized LCM Defect is the normalized gap between the two:

    K_L(n) = (L_prime(n) - L_sum(n)) / n^3

which reduces exactly (cancel the shared n/2 and the n^3, no approximation) to

    K_L(n) = (n^2 - n + 1 - sum_{d|n} d*phi(d)) / (2 n^2)

It measures how composite an integer is: a prime attains the ceiling exactly
(S = n^2 - n + 1, so K_L = 0), every composite falls short (K_L > 0). This is
the complement of the deformation tax, which instead vanishes on the rigid
prime powers: here a prime power still has a positive defect.

Columns: `n`, `kl`. Floats only, because a string column is never eligible as
an axis coordinate -- the convention for every dataset generator here.

Usage:
    python engine/data/datasets/kl_generator.py [--out PATH] [--max N]
    python engine/data/datasets/kl_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# engine/app/data, where build_spf, factor_exps and divisors_from_exps live.
# parents[2] is engine/; the prefix trick beats a relative import so this also
# runs as a plain script.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import build_spf, divisors_from_exps, factor_exps


KL_COLUMNS = ["n", "kl"]


def phi_sieve(n_max):
    """Euler's totient for every 0..n_max, by the totient sieve.

    Start from phi[i] = i and, for each prime, scale out the factor (p-1)/p;
    a slot still equal to its index at the end of the marking pass is prime and
    is the only one that triggers a pass.
    """
    phi = np.arange(n_max + 1, dtype=np.int64)
    for i in range(2, n_max + 1):
        if phi[i] == i:
            phi[i::i] -= phi[i::i] // i
    return phi


def divisor_sum_d_phi(n_max, phi):
    """S[m] = sum_{d|m} d*phi(d), for every m <= n_max, by a divisor sieve.

    Each d contributes d*phi[d] to exactly its multiples, which is the same set
    as "every m whose divisors include d". One pass per integer, O(N log N),
    instead of factoring and enumerating divisors of every m.
    """
    s = np.zeros(n_max + 1, dtype=np.int64)
    for d in range(1, n_max + 1):
        if phi[d]:
            s[d::d] += d * phi[d]
    return s


def lcm_defect(max_n):
    """(n, kl) arrays over n = 2..max_n, with the exact integer numerator.

    The numerator n^2 - n + 1 - S is an exact int64 for the ranges used (it
    stays well under 2^63 at 10^5), so a prime yields exactly 0 rather than 0
    up to a cancellation error: `kl == 0` in a rule has to be exactly true.
    """
    phi = phi_sieve(max_n)
    s = divisor_sum_d_phi(max_n, phi)
    n = np.arange(2, max_n + 1, dtype=np.int64)
    num = n * n - n + 1 - s[n]
    kl = num.astype(np.float64) / (2.0 * n * n)
    return n, kl


def is_prime_sieve(n_max):
    """Primality of every 0..n_max, for the selftest's iff."""
    prime = np.ones(n_max + 1, dtype=bool)
    prime[0] = prime[1] = False
    for p in range(2, int(n_max ** 0.5) + 1):
        if prime[p]:
            prime[p * p::p] = False
    return prime


def selftest(max_n=4000):
    """Check the reduced form against hand-worked values and a separate path."""
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-44s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    n, kl = lcm_defect(max_n)
    prime = is_prime_sieve(max_n)
    n_list = [int(v) for v in n]
    kl_list = [float(v) for v in kl]

    # Closed forms, worked by hand from S = sum d*phi(d) rather than taken from
    # the implementation. 4: S=11 -> 2/32; 6: S=21 -> 10/72; 8: S=43 -> 14/128;
    # 12: S=77 -> 56/288.
    pins = {4: 1 / 16, 6: 5 / 36, 8: 7 / 64, 12: 7 / 36}
    bad = [m for m, g in pins.items()
           if abs(kl_list[n_list.index(m)] - g) > 1e-12]
    check("hand-worked pins (4,6,8,12)", not bad, "mismatch at %s" % bad)

    # Zero exactly where n is prime, and nowhere else.
    zero = [v for v in n_list if kl_list[n_list.index(v)] == 0.0]
    check("kl == 0 exactly for primes",
          zero == [v for v in n_list if prime[v]],
          "zeros=%d primes=%d" % (len(zero), int(prime[2:max_n + 1].sum())))
    check("kl > 0 for every composite",
          all(kl_list[i] > 0 for i, v in enumerate(n_list) if not prime[v]))

    # The whole range against an independent factorization, divisors and phi.
    spf = build_spf(max_n)
    worst = 0.0
    for i, v in enumerate(n_list):
        exps = factor_exps(v, spf)
        s = 0
        for d in divisors_from_exps(exps):
            # phi from the factorization, not the sieve.
            pn = d
            for p, a in factor_exps(d, spf):
                pn -= pn // p
            s += d * pn
        num = v * v - v + 1 - s
        worst = max(worst, abs(kl_list[i] - num / (2.0 * v * v)))
    check("matches an independent factorization and phi",
          worst < 1e-15, "max deviation over %d rows: %.3e" % (len(n_list), worst))
    return "lcm defect selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_kl(max_n, out_path):
    """Write the kl dataset for n = 2..max_n."""
    n, kl = lcm_defect(max_n)
    df = pd.DataFrame({"n": n, "kl": kl}, columns=KL_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(description="True LCM Defect dataset generator")
    ap.add_argument("--out", default="kl.csv", help="output CSV path")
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

    df = generate_kl(args.max, args.out)
    print("wrote %s (%d rows x %d cols)" % (args.out, len(df), len(KL_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
