"""Self-contained dataset generator for the K(n) Explorer engine.

Builds the slim spectral geometry CSV the engine needs (see the property
whitelist below) from first principles: an SPF sieve plus per-integer
multiplicative assembly.  Unlike the original research notebook it never
constructs spectra or runs the blind inverse - the recovery/lattice/recovery
columns are intentionally dropped as decoration.

K(n) uses the exact closed-form (divisors of n, Euler totient phi):

    K(n) = [ sum_{d|n} phi(n/d) (d-1)^2 ] / (n-1)^2 - 1

which we evaluate in O(omega(n)) via the multiplicative forms
A(p^a) = 1 + 1/p - 1/p^(a+1)  and  B(p^a) = (p + a(p-1))/p:

    K(n) = [n^2 A(n) - 2n B(n) + n] / (n-1)^2 - 1      (exact rational)

RULE: a dataset is exactly n = 2..N.  No rows above N, row count always N-1.

Usage:
    python dataset_generator.py [--out PATH] [--max N] [--selftest]
"""

from __future__ import annotations

import argparse
import math
import random
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sympy.ntheory.primetest import is_lucas_prp

START = 2
MAX = 1_000_000
DEFAULT_OUT = Path(__file__).resolve().parent / "datasets" / "spectral_geometry_dataset_1m.csv"

COLUMNS = [
    "n", "K_exact", "K_float", "Omega", "omega",
    "is_prime", "is_prime_power", "is_semiprime", "is_squarefree",
    "is_powerful", "is_carmichael", "is_lucas_prp",
    "tau", "phi", "sigma", "rad",
    "phi_over_n", "sigma_over_n", "n_over_rad",
    "smallest_prime_factor", "largest_prime_factor",
    "max_exponent", "sum_exponents", "divisor_entropy",
    "number_of_prime_power_factors", "exponent_variance",
    "prime_factorization", "arithmetic_class",
]

GOLDEN_K = {
    2: "0", 3: "0", 4: "1/9", 5: "0", 6: "6/25", 7: "0", 8: "11/49",
    9: "1/8", 10: "20/81", 11: "0", 12: "53/121", 100: "1883/3267",
    102: "5686/10201", 997: "0", 1000: "236233/332667", 1009: "0",
    65536: "2146467839/4294836225", 998237: "0",
}

EXPECTED_COUNTS = {"carmichael": 43, "lucas_prp": 78717, "positive_K": 921501}
EXPECTED_ROWS = 999999


# ---------------------------------------------------------------- sieve ----

def build_spf(n_max):
    """SPF[i] = smallest prime factor of i (i <= n_max).

    The marking pass runs primes in ascending order, so the FIRST prime to reach
    a composite is by construction its smallest prime factor and the assignment
    must not clobber an earlier one. The unconditional slice write
    ``spf[i*i::i] = i`` let every later prime overwrite the earlier claim, which
    made SPF a *largest*-prime-factor array wherever a composite had two
    distinct primes (spf[30] came out 5, not 2).

    Nothing that multiplies over the factors noticed: K, phi, sigma, rad and tau
    are all order-independent, so the wrong array produced correct values and
    only the three order-sensitive columns came out wrong -- smallest_prime_factor
    and largest_prime_factor (which are primes[0] and primes[-1]) and the
    prime_factorization string, whose prime order was scrambled rather than
    sorted. Hence 46k of 99,999 rows in the shipped dataset had a factorization
    in neither ascending nor descending order.
    """
    spf = np.zeros(n_max + 1, dtype=np.int32)
    for i in range(2, n_max + 1):
        if spf[i] == 0:
            spf[i] = i
            if i * i <= n_max:
                seg = spf[i * i::i]
                seg[seg == 0] = i
                spf[i * i::i] = seg
    return spf


# ------------------------------------------------------- factor helpers ----

def factor_exps(n, spf=None):
    """Sorted [(prime, exponent), ...] factorization.

    The sieve fast path only applies when an SPF array is supplied and actually
    reaches n. Above that, sympy factors the number instead. This fallback used
    to live in metrics.py, which is why a second copy of this function existed
    under the same name in two modules; one implementation with one fallback is
    the point.
    """
    if spf is not None and n < len(spf):
        ex = []
        m = int(n)
        while m > 1:
            p = int(spf[m])
            c = 0
            while m % p == 0:
                m //= p
                c += 1
            ex.append((p, c))
        return ex
    from sympy import factorint

    return sorted((int(p), int(c)) for p, c in factorint(int(n)).items())


def divisors_from_exps(exps):
    """All divisors of a factored integer (sorted), from (prime, exponent) pairs.

    Works from the factorization rather than the sieve, so it is available on the
    sympy path too. divisors() below is the sieve-flavoured spelling.
    """
    ds = [1]
    for p, e in exps:
        base = list(ds)
        pe = 1
        for _ in range(e):
            pe *= p
            ds += [d * pe for d in base]
    ds.sort()
    return ds


def divisors(n, spf):
    """All divisors of n (sorted), built from the factorization."""
    return divisors_from_exps(factor_exps(n, spf))


# ------------------------------------------------------- scalar formulas ----

def divisor_entropy(ds, sigma):
    """Shannon entropy (nats) of d/sigma, normalized by ln(tau)."""
    tau = len(ds)
    if tau <= 1:
        return 0.0
    h = 0.0
    for d in ds:
        q = d / sigma
        h -= q * math.log(q)
    return h / math.log(tau)


def k_exact(n, exps):
    """K(n) as (reduced fraction string, float). Exact multiplicative form."""
    an = ad = bn = bd = 1
    for p, a in exps:
        an *= p ** (a + 1) + p ** a - 1
        ad *= p ** (a + 1)
        bn *= p * (a + 1) - a
        bd *= p
    s_num = n * n * an * bd - 2 * n * bn * ad + n * ad * bd   # n^2 A - 2n B + n
    den = ad * bd * (n - 1) ** 2
    num = s_num - den
    if num == 0:
        return "0", 0.0
    g = math.gcd(num, den)
    num //= g
    den //= g
    return "%d/%d" % (num, den), num / den


def is_carmichael_korselt(n, exps):
    """Korselt's criterion: n odd composite, squarefree, (p-1) | (n-1)."""
    if len(exps) < 2:
        return False
    if n % 2 == 0:
        return False
    nm1 = n - 1
    for p, a in exps:
        if a > 1:
            return False
        if nm1 % (p - 1) != 0:
            return False
    return True


# ------------------------------------------------------------ row builder ---

def core_row(n, exps):
    """Every per-integer quantity, keyed by its own name.

    This is the one place a row is computed. It returns the union of both
    schemas the engine uses and deliberately uses the CSV spellings
    (K_float, prime_factorization) for the two columns the carrier renames
    (K, factorization), so there is a single computation and a rename at each
    boundary rather than two implementations that drift. It did drift: metrics.py
    carried a copy that had lost divisor_entropy and the two
    *_prime_factor columns, which left the carrier ragged after any add_dataset.

    Columns that only exist in the carrier -- is_perfect and its neighbours,
    the twin/cousin/sexy flags, fibonacci/lucas -- are NOT here. They are either
    a whole-array sieve in the loader or a per-number sympy call in metrics, and
    neither belongs in the shared per-n body.
    """
    primes = [p for p, _ in exps]
    exps_v = [a for _, a in exps]
    omega = len(exps)
    om = sum(exps_v)

    rad = 1
    phi = 1
    sigma = 1
    tau = 1
    for p, a in exps:
        rad *= p
        phi *= p ** (a - 1) * (p - 1)
        sigma *= (p ** (a + 1) - 1) // (p - 1)
        tau *= a + 1

    ds = divisors_from_exps(exps)
    k_str, k_float = k_exact(n, exps)
    nppf = sum(1 for a in exps_v if a >= 2)
    evar = float(sum((a * omega - om) ** 2 for a in exps_v)) / (omega ** 3)

    is_prime = omega == 1 and om == 1
    is_pp = omega == 1 and om > 1
    is_sp = om == 2
    sqf = omega == om
    powf = all(a >= 2 for a in exps_v)
    if is_prime:
        arith = "prime"
    elif is_pp:
        arith = "prime_power"
    elif is_sp:
        arith = "semiprime"
    elif sqf:
        arith = "squarefree"
    elif powf:
        arith = "powerful"
    else:
        arith = "general_composite"

    return {
        "n": n,
        "K_exact": k_str,
        "K_float": k_float,
        "Omega": om,
        "omega": omega,
        "is_prime": is_prime,
        "is_prime_power": is_pp,
        "is_semiprime": is_sp,
        "is_squarefree": sqf,
        "is_powerful": powf,
        "is_carmichael": is_carmichael_korselt(n, exps),
        "is_lucas_prp": bool(is_lucas_prp(n)),
        "tau": tau,
        "phi": phi,
        "sigma": sigma,
        "rad": rad,
        "phi_over_n": phi / n,
        "sigma_over_n": sigma / n,
        "n_over_rad": n // rad,
        "smallest_prime_factor": primes[0],
        "largest_prime_factor": primes[-1],
        "max_exponent": max(exps_v),
        "sum_exponents": om,
        "divisor_entropy": divisor_entropy(ds, sigma),
        "number_of_prime_power_factors": nppf,
        "exponent_variance": evar,
        "prime_factorization": "*".join("%d^%d" % (p, a) for p, a in exps),
        "arithmetic_class": arith,
    }


def build_row(n, spf):
    """One CSV row: core_row, narrowed to the written columns."""
    return {k: core_row(n, factor_exps(n, spf))[k] for k in COLUMNS}


def generate(sample, spf):
    rows = [build_row(n, spf) for n in sample]
    df = pd.DataFrame(rows, columns=COLUMNS)
    return df


# -------------------------------------------------------------- selftest ----

def selftest(spf, max_n):
    from fractions import Fraction

    t0 = time.perf_counter()
    df = generate(list(range(START, max_n + 1)), spf)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-34s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    # The rule, as a test: a default dataset is exactly 2..N. These two hold
    # for any --max and are the teeth behind "no rows above N".
    check("row count = N-1", len(df) == max_n - 1,
          "(got %d, N=%d)" % (len(df), max_n))
    check("n unique", df["n"].is_unique)
    check("n in [2, %d]" % max_n,
          (df["n"] >= 2).all() and (df["n"] <= max_n).all())
    check("contiguous 2..N", list(df["n"]) == list(range(2, max_n + 1)))
    # The golden counts below were calibrated on the full 10^6 set, so they are
    # only meaningful there.
    if max_n == MAX:
        check("sample size = %d" % EXPECTED_ROWS, len(df) == EXPECTED_ROWS,
              "(got %d)" % len(df))

    # build_spf used to overwrite earlier claims, so the LAST prime to reach a
    # composite won and the array was really a largest-prime-factor array. Every
    # multiplicative quantity (K, phi, sigma, rad, tau) is order-independent and
    # stayed correct, so nothing else noticed. These three are the only
    # order-sensitive outputs, so they are what has to be pinned.
    def _is_spf(n):
        p = int(spf[n])
        return p >= 2 and n % p == 0 and not any(n % q == 0
                                                 for q in range(2, min(p, 60)))

    viol = [n for n in range(2, 20001) if not _is_spf(n)]
    check("sieve is a true smallest-prime-factor", not viol,
          "%d violations in 2..20000" % len(viol))
    check("smallest/largest prime factor agree with the sieve",
          all(int(s) == int(spf[int(n)])
              and int(l) == max(p for p, _ in factor_exps(int(n), spf))
              for n, s, l in zip(df["n"], df["smallest_prime_factor"],
                                 df["largest_prime_factor"])))
    order_ok = all(
        [int(t.split("^")[0]) for t in str(s).split("*")]
        == sorted(int(t.split("^")[0]) for t in str(s).split("*"))
        for s in df["prime_factorization"].values
    )
    check("prime factorization is ascending", order_ok)

    # Only the pins inside this range exist in df. Comparing against the whole
    # GOLDEN_K raised IndexError at any --max below 998237, because the lookup
    # indexes a row that was never generated.
    pins = {n: g for n, g in GOLDEN_K.items() if n <= max_n}
    nmiss = [n for n, g in pins.items()
             if df.loc[df["n"] == n, "K_exact"].iloc[0] != g]
    check("golden K_exact pairs (%d pins)" % len(pins), not nmiss,
          "mismatch at %s" % nmiss)

    cars = df["is_carmichael"].sum()
    luc = df["is_lucas_prp"].sum()
    posk = (df["K_float"] > 0).sum()
    check("carmichael = %d" % EXPECTED_COUNTS["carmichael"],
          cars == EXPECTED_COUNTS["carmichael"], "(got %d)" % int(cars))
    check("lucas_prp = %d" % EXPECTED_COUNTS["lucas_prp"],
          luc == EXPECTED_COUNTS["lucas_prp"], "(got %d)" % int(luc))
    check("positive K = %d" % EXPECTED_COUNTS["positive_K"],
          posk == EXPECTED_COUNTS["positive_K"], "(got %d)" % int(posk))

    # structural self-consistency spot checks on a deterministic sample
    rng = random.Random(1234)
    idx = rng.sample(range(len(df)), 1500)
    bad = 0
    for i in idx:
        nn = int(df["n"].iloc[i])
        ds = divisors(nn, spf)
        if sum(ds) != int(df["sigma"].iloc[i]):
            bad += 1
        if len(ds) != int(df["tau"].iloc[i]):
            bad += 1
        if abs(float(Fraction(df["K_exact"].iloc[i])) - float(df["K_float"].iloc[i])) > 1e-15:
            bad += 1
    check("sigma/tau/K structural consistency", bad == 0, "(bad=%d)" % bad)

    print("  assembled %d rows in %.1f s" % (len(df), time.perf_counter() - t0))
    return "selftest %s" % ("OK" if ok else "FAILED"), ok


# ------------------------------------------------------------------ main ----

def main(argv=None):
    ap = argparse.ArgumentParser(description="K(n) Explorer dataset generator")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output CSV path")
    ap.add_argument("--max", type=int, default=MAX, help="exhaustive range end")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    spf = build_spf(args.max)

    if args.selftest:
        msg, ok = selftest(spf, args.max)
        print(msg)
        return 0 if ok else 1

    t0 = time.perf_counter()
    sample = list(range(START, args.max + 1))
    print("sample size: %d  (n in [2, %d])" % (len(sample), max(sample)))
    df = generate(sample, spf)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print("wrote %s (%d rows x %d cols) in %.1f s"
          % (out, len(df), df.shape[1], time.perf_counter() - t0))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())