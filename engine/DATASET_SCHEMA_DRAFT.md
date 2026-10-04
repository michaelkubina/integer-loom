# Dataset schema — draft

`[open]` — a draft, not production. Nothing here binds the shipped engine; every
decision in it is open to change.

## Badge legend `[locked]`

Its position is not to be moved: a key that is not at the top is not read.

Two states, one badge. The badge answers *what may I safely do to this*, which is
the only question the file cares about. A thing is either decided or it is not.

| Badge | Means | Safe to |
| --- | --- | --- |
| `[open]` | not decided yet | change freely |
| `[locked]` | decided | change only deliberately, with everything downstream updated in the same commit |

`[locked]` means decided, not enforced. Where an enforcer exists — a selftest, a schema
check, a rule that fails when it is violated — the section says so. Where none exists
yet, `[locked]` means only *do not change this casually*.

**Where a badge goes:** at the **end** — of the bullet in free text, and of the row in a
table, where it is the **last column**.

## 1. General consensus / rules

What a default dataset is expected to be, before any question of which fields it
carries.

- **The files live in `engine/datasets/`, reachable from the root as `datasets`
  (symlink).** `[locked]`
- **Four datasets, differing only in magnitude, and the magnitude is in the name.**
  `[locked]`
- **A dataset file is named `default_<size>.csv`,** with the size in Python's
  underscore-separated form. `[locked]`
- **A default dataset is exactly `n = 2..N`.** No family sampling, no rows above `N`,
  and therefore a row count of `N-1` always. `[locked]`
- **Any schema change requires the renewal of all four.** `[locked]`

### Default datasets

| file | N | rows | |
| --- | --- | --- | --- |
| `default_1_000.csv` | 10^3 | 999 | `[locked]` |
| `default_10_000.csv` | 10^4 | 9,999 | `[locked]` |
| `default_100_000.csv` | 10^5 | 99,999 | `[locked]` |
| `default_1_000_000.csv` | 10^6 | 999,999 | `[locked]` |

The `n = 2..N` rule is enforced by the generator's own selftest
(`dataset_generator.py --selftest`), which asserts the row count, the range and
contiguity.

## 2. Standard fields

The first extraction, and not the complete one. A field's absence here is not a decision
to drop it.

| Field | What it computes | Math | $n = 12$ | |
| --- | --- | --- | --- | --- |
| `n` | The modulus itself. Every other field is a function of this one integer. | — | `12` | `[locked]` |
| `K` | The central scalar, as a float. Folds the whole divisor lattice into one number by asking how *lopsided* it is; primes score exactly `0`. The Y axis. | $K(n)=\dfrac{S(n)}{(n-1)^2}-1$<br>$S(n)=\sum_{k=0}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2$ | $\frac{53}{121}=0.43801653$ | `[locked]` |
| `K_exact` | The same value as a reduced fraction, and the **authority** — the float is rounded from it. Exact collisions between distinct `n` can only be certified in exact arithmetic; the float cannot prove them. | $K=p/q$, $\gcd(p,q)=1$ | `53/121` | `[locked]` |
| `Omega` | Prime factors **counted with multiplicity**. The Z axis. | $\Omega=\sum_i a_i$ | `3` | `[locked]` |
| `omega` | Prime factors **counted distinctly**. `Omega − omega` is the exponent content. | $\omega=\#\{i: p_i\mid n\}$ | `2` | `[locked]` |
| `factorization` | The factorisation as a string. Doubles as the inspector's label, and the loader parses it when the prime-extreme columns are absent. | $\prod_i p_i^{a_i}$ | `2^2*3^1` | `[locked]` |
| `M1` | First moment of the prime exponents, so $\exp(M_1)$ reconstructs $n$. | $M_1=\sum_i e_i\ln p_i=\ln n$ | `2.4849066` | `[locked]` |
| `M2` | Second moment of the prime exponents. | $M_2=\sum_i e_i(\ln p_i)^2$ | `2.1678550` | `[locked]` |

`M1` and `M2` are the two fields not in the files: both are computed on the fly today, by
the engine and separately by a notebook. They belong in the files.

The files spell two of these differently: `K_float` and `prime_factorization`.