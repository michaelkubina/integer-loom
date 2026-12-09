"""Third logarithmic moment: the example dataset generator.

    M3(n) = sum_i e_i (ln p_i)^3

over the prime factors with multiplicity, the same convention as the carrier's
M1 and M2. M3 is not a carrier column, so it adds information a rule cannot
already reconstruct from the existing columns.

A generator is one module in this folder exposing

    generate(max_n, out_path) -> DataFrame

and writing a CSV with `n` plus one or more numeric columns for n = 2..max_n.
See README.md for the contract and the one-line `--generate` route.
"""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

from app.data.dataset_generator import build_spf, factor_exps

COLUMNS = ["n", "M3"]


def third_log_moment(exps):
    """M3(n) = sum e_i (ln p_i)^3 for [(prime, exponent), ...]."""
    return sum(a * math.log(p) ** 3 for p, a in exps)


def generate(max_n, out_path):
    """Write M3 for n = 2..max_n and return the frame."""
    spf = build_spf(max_n)
    rows = [{"n": n, "M3": third_log_moment(factor_exps(n, spf))}
            for n in range(2, max_n + 1)]
    df = pd.DataFrame(rows, columns=COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df
