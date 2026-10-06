# Dataset schema — inventory, not specification

Undecided questions: §8.

*verified* = computed this session, range stated. *read* = quoted from a named file.

## 1. Engine contract

`engine/dataset_loader.py:17`. Running example **$n=12=2^2\cdot3^1$;** every value in the last column was read from `engine/datasets/spectral_geometry_dataset_1k.csv`.

### Required — a CSV missing any of these raises `DatasetError`

Five: `n`, `K`, `Omega`, `omega`, `sigma`. A CSV missing any of them raises rather than
loading a partial carrier. `sigma` joined by decision (`DRAFT §1`): the loader no longer
synthesises it when absent (`SCHEMA_TASK` §2). Their definitions are the draft's.

### Optional — arithmetic structure

| Field | What it computes | Math | $n=12$ |
| --- | --- | --- | --- |
| `arithmetic_class` | **[removed]** — see Optional — predicates below | — | — |

### Optional — predicates

**[removed]** — all fifteen columns (the retired predicates task, groups A–E).
Eight are default macros (`macros/macros.json`: `prime()`, `prime_power()`,
`semiprime()`, `squarefree()`, `powerful()`, `perfect()`, `abundant()`,
`deficient()`); seven are loose series files in `engine/series/`, reached by
`in_series('carmichael')` etc. A boolean column a default macro reproduces from
surviving columns is a second answer to a question the rule language already
answers, so the carrier stopped carrying them.

### On the fly — nothing, by decision `DRAFT §1`

The loader invents nothing: the axis aliases this section once listed (`X`, `X_log` /
`log_n`, `Y`, `Z`, `n_rows`) and the `sigma` fallback left with `SCHEMA_TASK` §2/§3.
Axes map from dataset fields (§4).

### Two silent fallbacks — contract behaviour, written down nowhere else

| Where | Behaviour |
| --- | --- |
| `dataset_loader.py:109-136` | An optional arithmetic column absent from the CSV is silently **not** added to the carrier — the file loads without complaint. A rule naming the missing column then returns `None`, which becomes "invalid rule" in the UI (`ui_main.py:1320`). The old predicate fallback that masked this per-column no longer exists. |
| `dataset_loader.py:102-104` | `K_exact` falls back to the `K_float` array when the exact column is absent, so an "exact" column can silently be float64. |


## 2. Generator output

22 columns (`dataset_generator.py:39`), identical schema across all four datasets in §3. Writes CSV spellings `K_float`/`prime_factorization`; loader renames at the boundary — one computation, one rename. That already prevented drift once (`dataset_generator.py:175-190`). `M1`/`M2` are generator columns (`SCHEMA_TASK` §1); the engine no longer computes either.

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
| adding `M₁`/`M₂` as columns | `[locked]` | `SCHEMA_TASK` §1 — the split consumer contract was the reason they were absent |
| canonical layer: required, optional, documented | `[open]` | TODO #2 |
| collision names | `[open]` | TODO #3 |
| `K₃` column | `[open]` | TODO #4 |
| additive curvature, `D(n)` columns | `[open]` | TODO #5 |
| machine-checkable `schema.py` | `[open]` | TODO #6 — would supply the enforcer that makes "a schema change renews all four" machine-checked rather than a habit |

**What the rule costs `[open]`:** the rare strata are thin — 618 powerful numbers
and 28 record-`τ` holders below `10^5` (max τ = 128, max ω = 6). They stay reachable
through `metrics.py` and `add_dataset`, so this is a reach question rather than a
correctness one.


## 4. Axes — the canonical default already exists

`engine/filter_engine.py:123`:

```python
PRESETS = [
    (("M1","K","M2"), ("M1","K(n)","M2"), {"name":"Moment-Fibre","intrinsic":True, ...}),
    (("M1","K","Omega"), ("ln n","K(n)","Omega"), {"name":"Separation"}),
]
```

`MOMENT_ORDERS = 2` (`:139`); selftest pins `preset_columns() == ("M1","K","M2")`. `M1`, `M2`, `K`,
`Omega`, `omega` are generator columns. `axis_column()` (`:1600`) addresses any key; a
per-axis picker may override any axis with any numeric field (`SCHEMA_TASK` §3/§4).

Trap gone: the loader no longer ships `out["Z"]`; the Separation z is the `Omega` column.

Design rule worth keeping (`filter_engine.py:139`): M₃ was dropped rather than left computed — *a moment nothing reads is a per-hover bincount*.

## 5. Canonical math

`K` in seven forms, all *read*:

| form | expression | source |
| --- | --- | --- |
| profile | `S(n)/(n−1)²−1` | `canonical-math.md` §3 |
| divisor | `Σ_{d\|n}φ(n/d)(d−1)²/(n−1)²−1` | `02` §2.2 |
| `E/C` | — | `01` §2.8 |
| `A/B`, cleared | `[B−2A−n²+3n−1]/(n−1)²` | `02` §2.2 |
| **multiplicative** (boxed) | — | `02` §2.2 |
| by class | — | `02` §2.3 |
| `D(n)` | `K(n²)−(n−1)/(n+1)²` | `canonical-math-appendix.md` A.2 |

**`K` is not multiplicative** (`02` §2.2); its pieces `A`, `B` are.

Also canonical, and also not columns:

| quantity | definition | source |
| --- | --- | --- |
| `M₁` | `ln n` | `.md` §9–10 |
| `M₂` | `Σeᵢ(ln pᵢ)²` | `.md` §9–10 |
| `Φ` | `(M₁,K,M₂)` | `.md` §9–10 |
| `λ_min` | `φ(n)` | `01` §2.6 |
| `λ_max` | `A(n)−n` | `01` §2.6 |
| `κ` | `(C−n)/φ(n)` | `03` §3.1 |
| `K_r` | tower | `13` §9.1 |
| additive curvature | `sopfr−Ω·n^{1/Ω}` | `13` §9.2 |

## 6. Gap

| Canonical | Column? | Otherwise |
| --- | --- | --- |
| `M₁` | yes | generator column; the selftest pins stored `M1` vs `np.log(n)` |
| **`M₂`** | **yes** | generator column — the notebook's own computation is the last duplicate |
| `φ(n)` | yes | — |
| `A(n)`,`B(n)` | no | — |
| `λ_max` | no | follows from `A(n)` |
| `κ` | no | — |
| `K₂` | no | **free** — `K₂ ≡ K` |
| `K_r`, r≥3 | no | needs divisors |
| additive curvature, `D(n)` | no | — |

**Consequence:** `K` is not re-derivable from the dataset alone — the divisor sums it consumes are absent, so a row cannot be audited against the canonical form without recomputing from `prime_factorization`.

## 7. Cost, and correctness

SPF sieve, no O(n) profile anywhere in the generator.

| class | cost |
| --- | --- |
| `M₁` | O(1) |
| `M₂`, `A`, `B`, `κ`, `D`, additive curvature, `K₂` | O(ω(n)) |
| `K_r`, r ≥ 3 | O(τ(n)) |

**Nothing is O(n).** Candidate rule: no column may be.

`k_exact` (`dataset_generator.py:176`) is the multiplicative form, and stores exact fraction + float. *verified:*

| against | disagreements | range |
| --- | --- | --- |
| the cleared form | 0/1099 | — |
| **the primary profile definition** (`canonical-math.md` §3) | **0/15** | up to 223,092,870 |
| `K₂ ≡ K` | 0/400 | — |
| `D = 0 ⟺ prime`, via the n² route | 0/300 | — |

Throughput not claimed — an earlier timing measured sympy, not the sieve, and was withdrawn.

## 8. TODO

| # | Question | Settled by |
| --- | --- | --- |
| 1 | Do `M₁`/`M₂` become columns or stay engine-derived? | **settled** — columns, `DRAFT §1`/§2, `SCHEMA_TASK` §1 |
| 2 | Is a canonical layer required, optional, or documented only? | 1, and whether the 10⁶ set is regenerated |
| 3 | Names for the collisions below | which objects actually become columns |
| 4 | Does `K₃` get a column? | product feature or verification tool |
| 5 | Do additive curvature and `D` get columns? | — |
| 6 | Prose or machine-checkable `schema.py`? | drift matters more than ceremony? |
| 7 | Rename the loader's `Z` to show it is a fallback? | **settled** — `Z` is dropped with the loader-derived aliases, `DRAFT §1` |

## 9. Collisions and traps

One symbol, two meanings — the reader has to be told which:

| symbol | meaning 1 | meaning 2 |
| --- | --- | --- |
| `A(n)` | divisor sum `(id*φ)` (`02` §2.2) | additive curvature (`13` §9.2) |
| `A_n` | divisor sum as above | matrix `B_n+J_n` (`00` §1.1) |
| `E(n)` | divisor sum (`01` §2.8) | embedding vector ℝ⁸ (`18`) |
| `M₂` | canonical (`.md` §9) | `(log N)²` in a stale checkpoint |

Traps:

| where | trap |
| --- | --- |
| `dataset_generator.py:113` | the only sympy call left is `factorint`, reached only above the SPF sieve (`factor_exps`, :93-101). The per-row `is_lucas_prp`/`is_carmichael_korselt` pair left with the predicates; there is one implementation and one fallback now |
| `dataset_loader.py:109-136` | a missing optional column loads silently — the file opens, the carrier just lacks it, and a rule naming it evaluates `None` ("invalid rule") instead of erroring. Documented in §1 "Two silent fallbacks" — `sigma` is no longer optional, so it falls outside this row |

**The one re-invented wheel:** the moment-hierarchy notebook still computes `M₁`/`M₂` (`compute_fibres_and_moments`, own `sieve_min`). The engine stopped: `M1`/`M2` are generator columns now. The notebook re-factorizes what the dataset already ships.
