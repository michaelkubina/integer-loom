# Carrier schema

The authority for what a carrier carries. Every field a carrier must have is
listed in §2; a field's absence from that table is a decision to drop it.

## Badge legend `[locked]`

Its position is not to be moved: a key that is not at the top is not read.

Two states, one badge. The badge answers *what may I safely do to this*, which is
the only question the file cares about. A thing is either decided or it is not.

| Badge | Means | Safe to |
| --- | --- | --- |
| `[locked]` | decided | change only deliberately, with everything downstream updated in the same commit |

`[locked]` means decided, not enforced. Where an enforcer exists — a selftest, a schema
check, a rule that fails when it is violated — the section says so. Where none exists
yet, `[locked]` means only *do not change this casually*.

**Where a badge goes:** at the **end** — of the bullet in free text, and of the row in a
table, where it is the **last column**.

## 1. General consensus / rules

What a carrier is expected to be, before any question of which fields it
carries.

- **The carrier lives in `engine/data/carriers/`.** `[locked]`
- **One carrier, named for the configured total size.** `[locked]`
- **A carrier file is named `carrier_<size>.csv`,** with the size in Python
  integer form: `carrier_100_000.csv`. `[locked]`
- **A carrier is exactly `n = 2..N`.** No family sampling, no rows above `N`,
  and therefore a row count of `N-1` always. `[locked]`
- **Any schema change requires regenerating the carrier.** `[locked]`
- **The loader invents nothing.** Every whole-set array is a column of the file; no
  column is computed for the whole set at load time. The axis aliases that once were
  synthesised (`log_n`, `X`, `X_log`, `Y`, `Z`, `n_rows`) and the `sigma` fallback are
  gone with it: axes map from carrier fields, and `sigma` must be present. `[locked]`

### The carrier

| file | N | rows | |
| --- | --- | --- | --- |
| `carrier_100_000.csv` | 10^5 | 99,999 | `[locked]` |

The default total is 100,000; any other total uses the same `carrier_<N>.csv`
pattern.

The `n = 2..N` rule is enforced by the generator's own selftest
(`app/data/dataset_generator.py --selftest`), which asserts the row count, the range and
contiguity.

## 2. Standard fields

The fields a carrier carries, and all of them are required: a file missing any of
these does not load. A field's absence from this table is a decision to drop it.

| Field | What it computes | Math | $n = 12$ | |
| --- | --- | --- | --- | --- |
| `n` | The modulus itself. Every other field is a function of this one integer. | — | `12` | `[locked]` |
| `K` | The central scalar, as a float. Folds the whole divisor lattice into one number by asking how *lopsided* it is; primes score exactly `0`. The Y axis. | $K(n)=\dfrac{S(n)}{(n-1)^2}-1$<br>$S(n)=\sum_{k=0}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2$ | $\frac{53}{121}=0.43801653$ | `[locked]` |
| `K_exact` | The same value as a reduced fraction, and the **authority** — the float is rounded from it. Exact collisions between distinct `n` can only be certified in exact arithmetic; the float cannot prove them. | $K=p/q$, $\gcd(p,q)=1$ | `53/121` | `[locked]` |
| `Omega` | Prime factors **counted with multiplicity**. The Z axis. | $\Omega=\sum_i a_i$ | `3` | `[locked]` |
| `omega` | Prime factors **counted distinctly**. `Omega − omega` is the exponent content. | $\omega=\#\{i: p_i\mid n\}$ | `2` | `[locked]` |
| `tau` | Number of positive divisors — the size of the lattice the gcd profile sweeps. | $\tau=\prod_i(a_i+1)$ | `6` | `[locked]` |
| `phi` | Euler's totient: how many `k` in $0..n-1$ are coprime to `n`. Also the smallest eigenvalue. | $\varphi=n\prod_i\left(1-\frac1{p_i}\right)$ | `4` | `[locked]` |
| `sigma` | Sum of divisors. Only interesting against $2n$, which is what `perfect()` / `abundant()` / `deficient()` compare. | $\sigma=\prod_i\dfrac{p_i^{a_i+1}-1}{p_i-1}$ | `28` | `[locked]` |
| `rad` | The radical: `n` with every exponent stripped to 1. Equals `n` exactly when `n` is squarefree. | $\mathrm{rad}(n)=\prod_i p_i$ | `6` | `[locked]` |
| `smallest_prime_factor`<br>`largest_prime_factor` | The two ends of the prime support. Their ratio is the spread the balanced-vs-unbalanced argument turns on: `K` is not a monotone measure of compositeness, because `K` responds to the *scale distribution* of the factors. | $\min_i p_i$, $\max_i p_i$ | `2` / `3` | `[locked]` |
| `max_exponent` | The largest single exponent. Separates a genuinely **powerful** number from one that merely contains a square somewhere. | $\max_i a_i$ | `2` | `[locked]` |
| `number_of_prime_power_factors` | How many primes occur to exponent $\ge 2$. `0` squarefree, `omega` for a perfect power. Counts repeated *sites*, not repetitions. | $\#\{i: a_i\ge 2\}$ | `1` | `[locked]` |
| `exponent_variance` | How *unequal* the exponents are across the support. Exactly `0` when they are all equal, so `0` for every squarefree number and every perfect power. | $\dfrac{\sum_i\left(a_i\omega-\Omega\right)^2}{\omega^3}$ | $\frac{1+1}{8}=\frac14$ | `[locked]` |
| `divisor_entropy` | The **Shannon entropy** of the divisor-mass distribution $d/\sigma$, normalized by $\ln\tau$: how evenly divisor mass spreads across the lattice. **Low** when the mass sits on one divisor, **high** when it is spread evenly: over the 1k set it runs `0.011` at `n=997` (prime) to `0.918` at `n=2`. | $\dfrac{-\sum_{d\mid n}\frac{d}{\sigma}\ln\frac{d}{\sigma}}{\ln\tau}$<br>$\sum_d d/\sigma=1$ | `0.84723148` | `[locked]` |
| `factorization` | The prime support as a string. The on-disk spelling of the factorisation field; the loader deserialises it once at load into the queryable CSR (`offsets, primes, exps`) that the fibre queries and the inspector hover read from. | $\prod_i p_i^{a_i}$ | `2^2*3^1` | `[locked]` |
| `M1` | First moment of the prime exponents, so $\exp(M_1)$ reconstructs $n$. | $M_1=\sum_i e_i\ln p_i=\ln n$ | `2.4849066` | `[locked]` |
| `M2` | Second moment of the prime exponents. | $M_2=\sum_i e_i(\ln p_i)^2$ | `2.1678550` | `[locked]` |

`M1` and `M2` are columns of the files, computed once by the generator. There is no second
engine route: the selftest pins the stored `M1` against `np.log(n)` instead of a live
`bincount`.

The files spell two of these differently: `K_float` and `prime_factorization`.