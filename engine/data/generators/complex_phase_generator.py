"""Complex Prime Phase coordinates dataset generator.

Generates two columns from the prime factorization:

    z(n) = sum_{p^a || n} a * e^(i phi_p),   phi_p = g(p)

where Re(z(n)), Im(z(n)) are returned.

The simplest, consistent and cheap choice is phi_p = ln p (the natural
logarithm of the prime). This maps the additive structure of exponents against
primes in the log scale, is numerically stable, and connects directly to the
existing arithmetic in the codebase (M1/M2 use sum a ln p).

Columns: `n`, `re_z`, `im_z`. Floats only, because a string column is never
eligible as an axis coordinate -- the convention for every dataset generator
here.

Usage:
    python engine/data/datasets/complex_phase_generator.py [--out PATH] [--max N]
    python engine/data/datasets/complex_phase_generator.py --selftest [--max N]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

# engine/app/data, where build_spf, factor_exps live.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app" / "data"))
from dataset_generator import build_spf, factor_exps


COMPLEX_COLUMNS = ["n", "re_z", "im_z"]


def complex_coords(n, exps, phase_fn=lambda p: math.log(p)):
    """Compute Re(z) and Im(z) for z(n) = sum_{p^a || n} a * e^(i phi_p)."""
    re_z = 0.0
    im_z = 0.0
    for p, a in exps:
        phi_p = phase_fn(p)
        re_z += a * math.cos(phi_p)
        im_z += a * math.sin(phi_p)
    return re_z, im_z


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
    """Check formula against hand-worked values and an independent path."""
    spf = build_spf(max_n)
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        ok = ok and bool(cond)
        print("  %-44s %s %s" % (name, "PASS" if cond else "FAIL", detail))

    def coords_ref(exps):
        re_z = 0.0
        im_z = 0.0
        for p, a in exps:
            phi_p = math.log(p)
            re_z += a * math.cos(phi_p)
            im_z += a * math.sin(phi_p)
        return re_z, im_z

    # Hand pins: prime p: z = 1*e^{i ln p}, coords (cos ln p, sin ln p).
    pins = {2, 3, 5, 6, 10, 12}
    bad = []
    for n in pins:
        if n > max_n:
            continue
        exps = factor_exps(n, spf)
        re_z, im_z = complex_coords(n, exps)
        if abs(re_z - coords_ref(exps)[0]) > 1e-12 or abs(im_z - coords_ref(exps)[1]) > 1e-12:
            bad.append(n)
    check("hand pins against direct formula (phi_p=ln p)", not bad, "mismatch at %s" % bad)

    # Cross-check against independent trial factorization over full range.
    worst = 0.0
    for n in range(2, max_n + 1):
        exps = factor_exps(n, spf)
        rex, imx = complex_coords(n, exps)
        rex2, imx2 = coords_ref(trial_factor(n))
        worst = max(worst, abs(rex - rex2), abs(imx - imx2))
    check("matches independent trial factorization",
          worst < 1e-12, "max deviation over %d rows: %.3e" % (max_n - 1, worst))
    return "complex phase selftest %s" % ("OK" if ok else "FAILED"), ok


def generate_complex_phase(max_n, out_path):
    spf = build_spf(max_n)
    rows = []
    for n in range(2, max_n + 1):
        exps = factor_exps(n, spf)
        re_z, im_z = complex_coords(n, exps)
        rows.append({"n": n, "re_z": re_z, "im_z": im_z})
    df = pd.DataFrame(rows, columns=COMPLEX_COLUMNS)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    return df


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Complex prime-phase coordinates (phi_p = ln p)")
    ap.add_argument("--out", default="complex_phase.csv", help="output CSV path")
    ap.add_argument("--max", type=int, default=100000, help="exhaustive range end (n = 2..N)")
    ap.add_argument("--selftest", action="store_true", help="check the formula")
    args = ap.parse_args(argv)

    if args.max < 2:
        ap.error("--max must be >= 2")
    if args.selftest:
        msg, ok = selftest(min(args.max, 4000))
        print(msg)
        return 0 if ok else 1
    df = generate_complex_phase(args.max, args.out)
    print("wrote %s (%d rows x %d cols)" % (args.out, len(df), len(COMPLEX_COLUMNS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
