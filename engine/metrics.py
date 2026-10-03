"""On-demand metrics for arbitrary integers.

Computes the full row-set (same keys as dataset_loader.load_dataset) for any
integer set that extends beyond the base dataset's carrier. The per-integer
arithmetic is NOT reimplemented here: core_row in dataset_generator is the one
place a row is computed, and factor_exps carries the sympy fallback for n past
the sieve. This module only renames the two columns the carrier spells
differently (K_float -> K, prime_factorization -> factorization), adds the
carrier-only columns, and transposes rows into columns.

The rename used to be a second copy of the whole row body, 60 of 71 lines
identical after renaming. It had already drifted: it never produced
divisor_entropy, smallest_prime_factor or largest_prime_factor, so appending a
series left those three columns one row short of n. That was silent, because
no rule can reach them.
"""

from __future__ import annotations

import numpy as np
from sympy import isprime

from dataset_generator import build_spf, core_row, factor_exps

SIEVE_LIMIT = 2_000_000
_SPF_CACHE = {}


def _spf(m):
    """Cached SPF sieve up to m (only for m <= SIEVE_LIMIT)."""
    if m > SIEVE_LIMIT:
        return None
    for base in sorted(_SPF_CACHE):
        if base >= m:
            return _SPF_CACHE[base]
    arr = build_spf(int(m))
    _SPF_CACHE[len(arr) - 1] = arr
    return arr


def _seq_sets(m):
    """(fibonacci set, lucas set) with all terms <= m (generator conventions)."""
    from dataset_loader import _fibonacci, _lucas

    return set(_fibonacci(m)), set(_lucas(m))


def _safe_int64(vals):
    """int64 array from python ints, object dtype if any value overflows."""
    obj = np.asarray(list(vals), dtype=object)
    if obj.size == 0 or all(-2**63 <= int(x) <= 2**63 - 1 for x in obj):
        return obj.astype(np.int64)
    return obj


def metrics_for(n_array):
    """Full row dict (loader-compatible) for every unique n >= 2 in n_array.

    Returns the same structure as dataset_loader.load_dataset (without n_rows
    semantics beyond n) so appending rows to the carrier is a straight
    concatenate per key. It must cover EVERY carrier column: _append_rows
    concatenates per key it is given, so a key it does not produce keeps its old
    length and the carrier goes ragged. The selftest asserts that coverage.
    """
    vals = np.asarray(list(dict.fromkeys(int(v) for v in n_array)), dtype=np.int64)
    vals = np.sort(vals[vals >= 2])
    cap = int(vals.max()) if vals.size else 0
    spf = _spf(cap)
    fibs, lucas = _seq_sets(cap + 1) if vals.size else (set(), set())

    rows = []
    for v in vals:
        r = core_row(int(v), factor_exps(int(v), spf))
        two_n = 2 * int(v)
        r["K"] = r.pop("K_float")
        r["factorization"] = r.pop("prime_factorization")
        # Carrier-only columns. sigma and the exponents are already in the row,
        # so these are arithmetic on top of it rather than a second computation;
        # the twin/cousin/sexy flags are the per-number primality calls that the
        # loader does as one whole-array sieve, which would be ruinous per row.
        r["is_perfect"] = r["sigma"] == two_n
        r["is_abundant"] = r["sigma"] > two_n
        r["is_deficient"] = r["sigma"] < two_n
        r["is_twin_prime"] = r["is_prime"] and bool(isprime(int(v) + 2))
        r["is_cousin_prime"] = r["is_prime"] and bool(isprime(int(v) + 4))
        r["is_sexy_prime"] = r["is_prime"] and bool(isprime(int(v) + 6))
        r["is_fibonacci"] = int(v) in fibs
        r["is_lucas"] = int(v) in lucas
        rows.append(r)

    keys = rows[0].keys() if rows else []
    out = {
        "n": vals,
        "K_exact": np.array([r["K_exact"] for r in rows], dtype=object),
        "factorization": [r["factorization"] for r in rows],
    }
    for k in keys:
        if k in ("n", "K_exact", "factorization") or k.startswith("is_"):
            continue
        v = [r[k] for r in rows]
        if k == "arithmetic_class":
            out[k] = np.asarray(v, dtype=object)
        elif k in ("K", "phi_over_n", "sigma_over_n", "exponent_variance",
                   "divisor_entropy"):
            out[k] = np.asarray(v, dtype=np.float64)
        else:
            out[k] = _safe_int64(v)
    for k in ("is_prime", "is_prime_power", "is_semiprime", "is_squarefree",
              "is_powerful", "is_carmichael", "is_lucas_prp", "is_perfect",
              "is_abundant", "is_deficient", "is_twin_prime", "is_cousin_prime",
              "is_sexy_prime", "is_fibonacci", "is_lucas"):
        out[k] = np.asarray([r[k] for r in rows], dtype=bool)

    nf = vals.astype(np.float64)
    out["log_n"] = np.log(nf)
    out["X"] = nf
    out["X_log"] = np.log(nf)
    out["Y"] = out["K"]
    out["Z"] = out["Omega"].astype(np.float64)
    return out
