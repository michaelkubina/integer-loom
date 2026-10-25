"""Cyclicity Index dataset generator for the Integer Loom engine.

The Cyclicity Index is φ(n) / λ(n) where:
- φ(n) is Euler's totient function
- λ(n) is Carmichael's lambda function (exponent of the multiplicative group modulo n)

For n = 2..N, outputs a CSV with the floating-point ratio.

Only the float column is emitted (no exact string column): string fields are never
eligible as axis coordinates (axis picker only accepts numeric dtypes). This is
the convention for all dataset generators - emit only float/int columns.

Usage:
    python engine/data/datasets/cyclicity_generator.py [--out PATH] [--max N]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Import from the dataset generator in app/data/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app" / "data"))
from dataset_generator import build_spf, factor_exps


def carmichael_lambda(n, exps):
    """Carmichael's lambda function λ(n) from prime factorization.
    
    For n = ∏ p_i^a_i:
    - λ(2) = 1
    - λ(4) = 2
    - λ(2^a) = 2^(a-2) for a ≥ 3
    - λ(p^a) = φ(p^a) = p^(a-1)*(p-1) for odd prime p
    - λ(n) = lcm(λ(p_1^a_1), ..., λ(p_k^a_k))
    """
    lambdas = []
    for p, a in exps:
        if p == 2:
            if a == 1:
                lambdas.append(1)
            elif a == 2:
                lambdas.append(2)
            else:  # a >= 3
                lambdas.append(1 << (a - 2))  # 2^(a-2)
        else:
            # For odd prime: λ(p^a) = p^(a-1) * (p-1)
            lambdas.append(p ** (a - 1) * (p - 1))
    
    # lcm of all components
    result = 1
    for lam in lambdas:
        result = result * lam // math.gcd(result, lam)
    return result


def phi_exact(n, exps):
    """Euler's totient φ(n) from prime factorization."""
    phi = 1
    for p, a in exps:
        phi *= p ** (a - 1) * (p - 1)
    return phi


def cyclicity_row(n, exps):
    """Compute φ(n)/λ(n) as exact rational and float."""
    phi = phi_exact(n, exps)
    lam = carmichael_lambda(n, exps)
    
    if lam == 0:
        return {"n": n, "cyclicity_float": 0.0}
    
    num = phi_exact(n, exps)
    den = lam
    g = math.gcd(num, den)
    num //= g
    den //= g
    
    if num == 0:
        return {"n": n, "cyclicity_float": 0.0}
    
    if den == 1:
        return {"n": n, "cyclicity_float": float(num)}
    
    return {
        "n": n,
        "cyclicity_float": num / den,
    }


CYCLICITY_COLUMNS = ["n", "cyclicity_float"]


def generate_cyclicity(max_n, out_path):
    """Generate cyclicity index dataset for n = 2..max_n."""
    spf = build_spf(max_n)
    
    rows = []
    for n in range(2, max_n + 1):
        exps = factor_exps(n, spf)
        rows.append(cyclicity_row(n, exps))
    
    df = pd.DataFrame(rows, columns=CYCLICITY_COLUMNS)
    
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(description="Cyclicity Index dataset generator")
    ap.add_argument("--out", default="cyclicity_index.csv", help="output CSV path")
    ap.add_argument("--max", type=int, default=100000, help="exhaustive range end (n = 2..N)")
    args = ap.parse_args(argv)
    
    if args.max < 2:
        ap.error("--max must be >= 2")
    
    df = generate_cyclicity(args.max, args.out)
    print(f"wrote {args.out} ({len(df)} rows x {len(CYCLICITY_COLUMNS)} cols)")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())