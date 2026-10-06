"""On-demand metrics for arbitrary integers.

Computes the full row-set (same keys as dataset_loader.load_dataset) for any
integer set that extends beyond the base dataset's carrier. The per-integer
arithmetic is NOT reimplemented here: core_row in dataset_generator is the one
place a row is computed, and factor_exps carries the sympy fallback for n past
the sieve. This module only renames the two columns the carrier spells
differently (K_float -> K, prime_factorization -> factorization) and transposes
rows into columns.

The rename used to be a second copy of the whole row body, 60 of 71 lines
identical after renaming. It had already drifted: it never produced
divisor_entropy, smallest_prime_factor or largest_prime_factor, so appending a
series left those three columns one row short of n. That was silent, because
no rule can reach them.
"""

from __future__ import annotations

import numpy as np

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

    rows = []
    for v in vals:
        r = core_row(int(v), factor_exps(int(v), spf))
        r["K"] = r.pop("K_float")
        r["factorization"] = r.pop("prime_factorization")
        rows.append(r)

    keys = rows[0].keys() if rows else []
    out = {
        "n": vals,
        "K_exact": np.array([r["K_exact"] for r in rows], dtype=object),
        "factorization": [r["factorization"] for r in rows],
    }
    for k in keys:
        if k in ("n", "K_exact", "factorization"):
            continue
        v = [r[k] for r in rows]
        if k in ("K", "phi_over_n", "sigma_over_n", "exponent_variance",
                 "divisor_entropy"):
            out[k] = np.asarray(v, dtype=np.float64)
        else:
            out[k] = _safe_int64(v)

    nf = vals.astype(np.float64)
    out["log_n"] = np.log(nf)
    out["X"] = nf
    out["X_log"] = np.log(nf)
    out["Y"] = out["K"]
    out["Z"] = out["Omega"].astype(np.float64)
    return out
