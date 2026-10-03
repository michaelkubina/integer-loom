# Dataset schema — inventory, not specification

Undecided questions: §8. Decision state per item: badge legend below.

*verified* = computed this session, range stated. *read* = quoted from a named file.

## 0. Badge legend

Five states, one badge. The badge answers *what may I safely do to this*, which is
the only question the file cares about.

| Badge | Means | Safe to |
| --- | --- | --- |
| `[open]` | not decided | change freely; nothing depends on it yet |
| `[mostly-decided]` | direction chosen, details outstanding | build on it, but expect the details to move |
| `[locked]` | settled **and** enforced | change only with the enforcement and everything downstream updated in the same commit |
| `[deprecated]` | legacy — still ships, nothing new may use it | keep for compatibility, drop without ceremony |
| `[removed]` | gone | read only as history; not in any build |

Two rules that keep the badges honest:

- `[locked]` requires an **enforcer** — a selftest, a schema check, a rule that
  fails when it is violated. A decision nothing checks is `[mostly-decided]`,
  however settled it feels.
- `deprecated → removed` is a deletion, and deletions are `[open]` until the
  owner calls them. Nothing here self-demotes.

Badges appear in §3 for now; later sections adopt them as each is decided.

## 1. Engine contract

`engine/dataset_loader.py:17`. Running example **$n=12=2^2\cdot3^1$;** every value in the last column was read from `engine/datasets/spectral_geometry_dataset_1k.csv`.

### Required — a CSV missing any of these raises `DatasetError`

| Field | What it computes | Math | $n=12$ |
| --- | --- | --- | --- |
| `n` | The modulus itself. Every other column is a function of this one integer, so the dataset is a per-integer table keyed by `n`. | — | `12` |
| `K_float`<br>aliases `K`, `K(n)` | **The central scalar.** Folds the whole divisor lattice into one number by asking how *lopsided* it is: primes score exactly `0`, and `K` rises both with how many primes there are and with how unequal they are. The Y axis. | $K(n)=\dfrac{S(n)}{(n-1)^2}-1$<br>$S(n)=\sum_{k=0}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2$ | $\frac{53}{121}=0.43801653$ |
| `Omega` | Prime factors **counted with multiplicity** — the size of the factorisation. The Z axis. | $\Omega=\sum_i a_i$ | `3` |
| `omega` | Prime factors **counted distinctly**. Against `Omega` it separates squarefree numbers (`omega == Omega`) from repeated factors; the gap `Omega − omega` is the exponent content. | $\omega=\#\{i: p_i\mid n\}$ | `2` |

### Optional — arithmetic structure

| Field | What it computes | Math | $n=12$ |
| --- | --- | --- | --- |
| `K_exact` | `K` as a reduced fraction string, and the **authority** — the float is rounded *from* it. Exists because exact collisions between distinct `n` can only be certified in exact arithmetic; the float cannot prove them. | $K=p/q$, $\gcd(p,q)=1$ | `53/121` |
| `prime_factorization`<br>alias `factorization` | The factorisation as a string. Doubles as the inspector's label; the loader parses it when the prime-extreme columns are absent. | $\prod_i p_i^{a_i}$ | `2^2*3^1` |
| `tau` | Number of positive divisors — the size of the lattice the gcd profile sweeps. Also the count of distinct eigenvalues in the generic case. | $\tau=\prod_i(a_i+1)$ | `6` |
| `phi` | Euler's totient: how many `k` in $0..n-1$ are coprime to `n`. Load-bearing past its arithmetic role — it equals the *smallest* eigenvalue, which is what makes exact prime recovery possible from two scalars. | $\varphi=n\prod_i\left(1-\frac1{p_i}\right)$ | `4` |
| `sigma` | Sum of divisors. Only interesting against $2n$, which is what the three perfect/abundant/deficient flags compare. | $\sigma=\prod_i\dfrac{p_i^{a_i+1}-1}{p_i-1}$ | `28` |
| `rad` | The radical: `n` with every exponent stripped to 1. Equals `n` exactly when `n` is squarefree. | $\mathrm{rad}(n)=\prod_i p_i$ | `6` |
| `n_over_rad` | How much `n` exceeds its own radical. `1` iff squarefree; otherwise the product of the excess powers. A direct squarefreeness test. | $n/\mathrm{rad}(n)$ | `2` |
| `phi_over_n` | Totient density $\prod(1-1/p)$. Depends on the prime **support only** — exponents do not appear — which is what makes it a Regime-I quantity. | $\prod_i\left(1-\frac1{p_i}\right)$ | `1/3` |
| `sigma_over_n` | Abundance ratio, the classical mean-of-divisors density. Unlike `phi_over_n` it *does* feel the exponents. | $\sigma/n$ | `7/3` |
| `smallest_prime_factor`<br>`largest_prime_factor` | The two ends of the prime support. Their ratio is the spread the balanced-vs-unbalanced argument turns on: `K` is not a monotone measure of compositeness, because `K` responds to the *scale distribution* of the factors. | $\min_i p_i$, $\max_i p_i$ | `2` / `3` |
| `max_exponent` | The largest single exponent. Separates a genuinely **powerful** number from one that merely contains a square somewhere. | $\max_i a_i$ | `2` |
| `sum_exponents` | $\sum_i a_i$ — identical to `Omega`, kept because it reads better beside `max_exponent`. | $\sum_i a_i=\Omega$ | `3` |
| `number_of_prime_power_factors` | How many primes occur to exponent $\ge 2$. `0` squarefree, `omega` for a perfect power. Counts repeated *sites*, not repetitions. | $\#\{i: a_i\ge 2\}$ | `1` |
| `exponent_variance` | How *unequal* the exponents are across the support. Exactly `0` when they are all equal, so `0` for every squarefree number and every perfect power. | $\dfrac{\sum_i\left(a_i\omega-\Omega\right)^2}{\omega^3}$ | $\frac{1+1}{8}=\frac14$ |
| `divisor_entropy` | How evenly divisor mass spreads across the lattice — a concentration measure. **Low** when divisors are lopsided, **high** when they are many and comparable: over the 1k set it runs `0.011` at `n=997` (prime; the mass sits on `997`) to `0.918` at `n=2`. | $\dfrac{-\sum_{d\mid n}\frac{d}{\sigma}\ln\frac{d}{\sigma}}{\ln\tau}$<br>$\sum_d d/\sigma=1$ | `0.84723148` |
| `arithmetic_class` | One mutually exclusive structural label, assigned in priority order. 1k counts: `general_composite` 339, `semiprime` 288, `prime` 168, `squarefree` 151, `powerful` 28, `prime_power` 25. | `prime` → `prime_power` → `semiprime` → `squarefree` → `powerful` → `general_composite` | `general_composite` |

### Optional — predicates

| Field | What it computes | Math | $n=12$ |
| --- | --- | --- | --- |
| `is_prime` | The prime ray. `K = 0` holds for exactly these and nothing else, so this flag and `K_float == 0` are two routes to one partition. | $\omega=1\wedge\Omega=1$ | `False` |
| `is_prime_power` | A single repeated prime, any exponent. Split from `prime` because $K(p^a)$ does not behave like the $1/p$ that $K\sim\sum 1/p$ suggests. | $\omega=1$ | `False` |
| `is_semiprime` | Exactly two prime factors with multiplicity — $p^2$ or $pq$. The stratum the inversion theorem is about. | $\Omega=2$ | `False` |
| `is_squarefree` | No repeated factor. Equivalent to `omega == Omega` and to `n_over_rad == 1`. | $\forall i,\ a_i=1$ | `False` |
| `is_powerful` | Every exponent $\ge 2$. The condition the $p\ne q$ guard in the semiprime inversion exists to avoid — the $pq$ form degenerates to $2K(p^2)$ on the diagonal. | $\forall i,\ a_i\ge 2$ | `False` |
| `is_carmichael` | **Korselt's criterion**: odd, composite, squarefree, $(p-1)\mid(n-1)$ for every $p\mid n$. A composite satisfying Fermat for every base — the exact obstruction the blind-inverse work meets. | odd $\wedge\omega\ge2\wedge$ sqfree $\wedge\forall p\mid n:\ (p-1)\mid(n-1)$ | `False` (even) |
| `is_lucas_prp` | A **Lucas probable prime**: passes the Lucas test, composite. The second independent route by which a composite survives a primality test. | `sympy…is_lucas_prp` | `False` |

$n=12$ exercises none of the interesting predicates. The two that earn their column:

| $n$ | factorization | `is_carmichael` | `is_lucas_prp` |
| --- | --- | --- | --- |
| `323` | `17^1*19^1` | `False` | **`True`** |
| `561` | `3^1*11^1*17^1` | **`True`** | `False` |

### Loader-derived — computed, never read from the CSV

| Field | What it computes | Math | $n=12$ |
| --- | --- | --- | --- |
| `X` | The raw modulus as a coordinate. | $n$ | `12.0` |
| `X_log` / `log_n` | Natural log of `n`; the two are the same array, written both ways because the switchable axis is addressed both ways in the rule language. | $\ln n$ | `2.4849066` |
| `Y` | The curvature, wired straight into the coordinate system. | $K$ | `0.43801653` |
| `Z` | The depth axis. **This is the Separation fallback, not the engine's z** — see §4. | $\Omega$ | `3.0` |
| `n_rows` | Row count, so the window can size itself without a second pass. | — | `999` |
| `is_perfect` | `sigma` exactly $2n$. Only `6, 28, 496` below $10^3$; the loader reports `3`. | $\sigma=2n$ | `False` |
| `is_abundant` | `sigma` above $2n$. Here $28>24$. | $\sigma>2n$ | **`True`** |
| `is_deficient` | `sigma` below $2n$ — the case for almost every `n`. | $\sigma<2n$ | `False` |
| `is_twin_prime` | A prime with $n+2$ also prime. | `is_prime` $\wedge$ $n{+}2$ prime | `False` |
| `is_cousin_prime` | A prime with $n+4$ also prime. | `is_prime` $\wedge$ $n{+}4$ prime | `False` |
| `is_sexy_prime` | A prime with $n+6$ also prime. | `is_prime` $\wedge$ $n{+}6$ prime | `False` |

The last three gate on `is_prime`, so they are empty for composites. $n=5$ shows all three at once: twin $(5,7)$ ✔, cousin $(5,9)$ ✘, sexy $(5,11)$ ✔. Over the 1k set: `35`, `41`, `74`.

### Two silent fallbacks — contract behaviour, written down nowhere else

| Where | Behaviour |
| --- | --- |
| `dataset_loader.py:138-141` | `is_prime`, `is_semiprime`, `is_squarefree`, `is_prime_power` fall back to `lambda x: False`. A CSV **missing** any of them loads with every row reported negative — a plausible value, not an error. Only `is_carmichael` and `is_lucas_prp` genuinely compute (via sympy). |
| `dataset_loader.py:121` | `K_exact` falls back to the `K_float` array when the column is absent, so an "exact" column can silently be float64. |


## 2. Generator output

28 columns (`dataset_generator.py:46`), identical schema across all four datasets in §3. Writes CSV spellings `K_float`/`prime_factorization`; loader renames at the boundary — one computation, one rename. That already prevented drift once (`dataset_generator.py:329`).

## 3. Dataset set

`engine/datasets/`, reachable from the root as `datasets` (symlink).

**Rule `[locked]`:** a default dataset is exactly `n = 2..N`. No family sampling, no
rows above `N`, row count always `N-1`. Enforced by the generator's selftest: row
count, range, contiguity. All three fail loudly, so this is `[locked]` and not
merely `[mostly-decided]`.

The four files `[locked]` — always these four, named by magnitude:

| file | N | rows |
| --- | --- | --- |
| `spectral_geometry_dataset_1k.csv` | 10^3 | 999 |
| `spectral_geometry_dataset_10k.csv` | 10^4 | 9,999 |
| `spectral_geometry_dataset_100k.csv` | 10^5 | 99,999 |
| `spectral_geometry_dataset_1m.csv` | 10^6 | 999,999 |

**Any schema change renews all four `[locked]`.** The loader treats a missing column
as optional and drops it silently, so a partial migration fails invisibly.

### Decision states in this section

| Item | Badge | Note |
| --- | --- | --- |
| default set is exactly `n = 2..N` | `[locked]` | generator selftest |
| exactly four sets, named by magnitude | `[locked]` | §3, above |
| a schema change renews all four | `[locked]` | by hand; *not* machine-checked |
| adding `M₁`/`M₂` as columns | `[open]` | TODO #1 — the only reason `M₂` is absent is that two consumers each built their own |
| canonical layer: required, optional, documented | `[open]` | TODO #2 |
| collision names | `[open]` | TODO #3 |
| `K₃` column | `[open]` | TODO #4 |
| additive curvature, `D(n)` columns | `[open]` | TODO #5 |
| machine-checkable `schema.py` | `[open]` | TODO #6 — would supply the enforcer that makes "a schema change renews all four" machine-checked rather than a habit |
| rename loader `Z` to show it is a fallback | `[open]` | TODO #7 |

**What the rule costs `[open]`:** the rare strata are thin — 618 powerful numbers
and 28 record-`τ` holders below `10^5` (max τ = 128, max ω = 6). They stay reachable
through `metrics.py` and `add_dataset`, so this is a reach question rather than a
correctness one.


## 4. Axes — the canonical default already exists

`engine/filter_engine.py:129`:

```python
PRESETS = [
    (("M1","K","M2"), ("M1","K(n)","M2"), {"name":"Moment-Fibre","intrinsic":True, ...}),
    (("log_n","K","Omega"), ("ln n","K(n)","Omega"), {"name":"Separation"}),
]
```

`MOMENT_ORDERS = 2`; selftest pins `preset_columns() == ("M1","K","M2")`. `moments()` (`:1352`) computes M₁,M₂ by `np.bincount` over `prime_factorization`. `axis_column()` (`:1387`) addresses any key.

Trap: `dataset_loader.py:219` `out["Z"] = Omega` is the **Separation fallback**, not the engine's z. Reading the loader alone gives the wrong answer.

Design rule worth keeping (`filter_engine.py:141`): M₃ was dropped rather than left computed — *a moment nothing reads is a per-hover bincount*.

## 5. Canonical math

`K` in seven forms (*read*): profile `S(n)/(n−1)²−1` (`canonical-math.md` §3) · divisor `Σ_{d|n}φ(n/d)(d−1)²/(n−1)²−1` (`02` §2.2) · `E/C` (`01` §2.8) · `A/B` cleared `[B−2A−n²+3n−1]/(n−1)²` (`02` §2.2) · **multiplicative** (`02` §2.2, boxed) · by class (`02` §2.3) · `D(n)=K(n²)−(n−1)/(n+1)²` (`canonical-math-appendix.md` A.2).

Also: `M₁=ln n`, `M₂=Σeᵢ(ln pᵢ)²`, `Φ=(M₁,K,M₂)` (`.md` §9–10) · `λ_min=φ(n)`, `λ_max=A(n)−n` (`01` §2.6) · `κ=(C−n)/φ(n)` (`03` §3.1) · `K_r` tower (`13` §9.1) · additive curvature `sopfr−Ω·n^{1/Ω}` (`13` §9.2).

**`K` is not multiplicative** (`02` §2.2); its pieces `A`,`B` are.

## 6. Gap

| Canonical | Column? | Otherwise |
| --- | --- | --- |
| `M₁` | no | engine `moments()`; `log_n` in loader |
| **`M₂`** | **no** | engine `moments()` **+ notebook, duplicated** |
| `φ(n)` | yes | — |
| `A(n)`,`B(n)` | no | — |
| `λ_max` | no | follows from `A(n)` |
| `κ` | no | — |
| `K₂` | no | **free** — `K₂ ≡ K` |
| `K_r`, r≥3 | no | needs divisors |
| additive curvature, `D(n)` | no | — |

**Consequence:** `K` is not re-derivable from the dataset alone — the divisor sums it consumes are absent, so a row cannot be audited against the canonical form without recomputing from `prime_factorization`.

## 7. Cost, and correctness

SPF sieve, no O(n) profile anywhere in the generator. Classes: `M₁` O(1) · `M₂`,`A`,`B`,`κ`,`D`, additive curvature, `K₂` O(ω(n)) · `K_r` r≥3 O(τ(n)). **Nothing is O(n).** Candidate rule: no column may be.

`k_exact` (`dataset_generator.py:176`) is the multiplicative form. *verified:* 0/1099 vs the cleared form; **0/15 vs the primary profile definition** (`canonical-math.md` §3) up to 223,092,870; `K₂≡K` 0/400; `D=0⟺prime` via the n² route 0/300. Stores exact fraction + float. Throughput not claimed — an earlier timing measured sympy, not the sieve, and was withdrawn.

## 8. TODO

| # | Question | Settled by |
| --- | --- | --- |
| 1 | Do `M₁`/`M₂` become columns or stay engine-derived? | may the notebook stop computing them |
| 2 | Is a canonical layer required, optional, or documented only? | 1, and whether the 10⁶ set is regenerated |
| 3 | Names for the collisions below | which objects actually become columns |
| 4 | Does `K₃` get a column? | product feature or verification tool |
| 5 | Do additive curvature and `D` get columns? | — |
| 6 | Prose or machine-checkable `schema.py`? | drift matters more than ceremony? |
| 7 | Rename the loader's `Z` to show it is a fallback? | — |

## 9. Collisions and traps

`A(n)` = divisor sum `(id*φ)` (`02` §2.2) = additive curvature (`13` §9.2); `A_n` = matrix `B_n+J_n` (`00` §1.1). `E(n)` = divisor sum (`01` §2.8) = embedding vector ℝ⁸ (`18`). `M₂` = canonical (`\.md` §9) = `(log N)²` in a stale checkpoint.

`dataset_loader.py:136` — missing flag column falls back to a per-row Python loop. Harmless now; 10⁶ sympy calls if a column drops. `dataset_generator.py:37` uses sympy's `is_lucas_prp` per row while its neighbour `is_carmichael_korselt` is local; asymmetry unexplained.

**The one re-invented wheel:** `M₁`/`M₂` in two implementations and zero columns — engine (`filter_engine.py:1352`, vectorised) and the moment-hierarchy notebook (`compute_fibres_and_moments`, own `sieve_min`). The notebook re-factorizes what the dataset already ships. That is why `M₂` is absent: two consumers each built their own.
