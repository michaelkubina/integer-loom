# Optional predicates — removal task

The 15 `is_*` columns and `arithmetic_class` come out of the engine, the
carrier, the code and the notebook. A macro or a series replaces every one of
them. Target schema: 28 columns → 20.

Supersedes: `DATASET_SCHEMA_WIP.md` §1 "Optional — predicates" and
"Loader-derived", §2, §9.

## 1. Scope

16 columns, grouped by what replaces them — the groups have different work.

| group | columns | n | replaced by |
| --- | --- | ---: | --- |
| A | `is_prime`, `is_prime_power`, `is_semiprime`, `is_squarefree` | 4 | a macro that already exists |
| B | `is_powerful` | 1 | a new default macro |
| C | `is_perfect`, `is_abundant`, `is_deficient` | 3 | a macro that already exists |
| D | `is_carmichael`, `is_lucas_prp` | 2 | a series |
| E | `is_twin_prime`, `is_cousin_prime`, `is_sexy_prime`, `is_fibonacci`, `is_lucas` | 5 | a series |
| F | `arithmetic_class` | 1 | nothing; dropped |

### Why F goes

Its ladder (`dataset_generator.py:229-245`) is exactly groups A + B. With
`powerful()` added, all six labels are macro-replaceable. What macros cannot
give is the priority order — 36 is `powerful`, not `semiprime`, because the
ladder stops at the first match — and a mutually exclusive label is not a
filter a rule can express.

## 2. The replacement layer

### 2.1 Macros — nine defaults

Eight exist, one is new. Every body is verified equal to an independent
derivation on the 1k carrier.

| call | body | independent route for the test |
| --- | --- | --- |
| `prime()` | `K == 0` | `omega == 1 and Omega == 1` |
| `prime_power()` | `omega == 1 and K != 0` | `omega == 1 and Omega > 1` |
| `semiprime()` | `Omega == 2` | `Omega == 2`; second route `tau == 3 or (tau == 4 and n_over_rad == 1)` |
| `squarefree()` | `omega == Omega` | `n_over_rad == 1` |
| `general_composite()` | `K != 0` | `n_over_rad >= 1 and Omega > 1` |
| `perfect()` | `sigma == 2 * n` | `isin(n, (6, 28, 496))` |
| `abundant()` | `sigma > 2 * n` | `sigma_over_n > 2` |
| `deficient()` | `sigma < 2 * n` | `sigma_over_n < 2` |
| **`powerful()`** | **`n_over_rad % rad == 0`** — new | the shipped `prime_factorization` string, every exponent ≥ 2 |

`n_over_rad % rad == 0` because `n` is powerful ⟺ `rad(n)² | n` ⟺
`rad | n_over_rad`. Selects 53 rows on 1k = `prime_power` 25 + `powerful` 28,
and the factorization-string route agrees on all 53.

### 2.2 Series — seven loose files

`engine/series/*.txt`, one integer per line, dash-convention stems. **Not**
added to `manifest.json`, so nothing auto-loads and no carrier grows — the same
status as the four sets already in that folder.

| file | rule call | members in 2..10⁶ |
| --- | --- | ---: |
| `carmichael.txt` | `in_series('carmichael')` | 43 |
| `lucas-prp.txt` | `in_series('lucas-prp')` | 78,717 |
| `twin-primes.txt` | `in_series('twin-primes')` | 8,169 |
| `cousin-primes.txt` | `in_series('cousin-primes')` | 8,144 |
| `sexy-primes.txt` | `in_series('sexy-primes')` | 16,386 |
| `fibonacci.txt` | `in_series('fibonacci')` | 28 |
| `lucas-numbers.txt` | `in_series('lucas-numbers')` | 27 |

Three constraints, all load-bearing:

- **Generated over the full 2..10⁶ range.** From the 100k carrier these hold
  16 and 9,649 and silently miss 27 and 69,068. A partial set that reads as
  complete is the failure mode.
- **D comes out of the existing 1m CSV**, not out of a recomputation. The
  column is already there and already verified, and the generator loses the
  sympy call in this same task. Read with `pd.read_csv(..., usecols=[...])`.
- **E is loader-derived and was never in the CSV.** twin / cousin / sexy from a
  sieve to 10⁶+6; fibonacci and lucas from `dataset_loader`'s own
  `_fibonacci` / `_lucas`.

`lucas-prp.txt` is ~630 KB — the largest thing in the folder, and the honest cost
of the flag it replaces.

## 3. Decided

| question | answer |
| --- | --- |
| `is_carmichael`, `is_lucas_prp` | series, then the columns go |
| the eight loader-derived flags | all in scope |
| the four CSVs | stop writing the columns; regenerate all four |
| `interactive_visualization/` | in scope; notebook updated, HTML re-run |
| `powerful()` | added as a ninth default macro |
| series registration | loose `.txt`, **not** in `manifest.json` |
| `arithmetic_class` | dropped |
| inspector `carmichael` / `lucas-PRP` tags | **dropped** — see §4 |
| notebook class colouring and class histogram | **dropped** — see §8 |

## 4. Removal, per file

### `dataset_generator.py`

| lines | what |
| ---: | --- |
| 34 | `from sympy.ntheory.primetest import is_lucas_prp` — the module's only sympy import |
| 42-43 | 7 `COLUMNS` entries |
| 49 | `arithmetic_class` |
| 176-188 | `is_carmichael_korselt` — whole function, only caller is line 258 |
| 204-207 | `core_row` docstring, "is_perfect and its neighbours" |
| 229-233 | the 5 locals `is_prime`, `is_pp`, `is_sp`, `sqf`, `powf` |
| 234-245 | the `arith` ladder — group F |
| 253-259 | 7 dict keys |
| 275 | `arithmetic_class` dict key |
| 59 | `EXPECTED_COUNTS` loses `carmichael` and `lucas_prp`; `positive_K` stays |
| 352-358 | the two count checks |

### `dataset_loader.py`

| lines | what |
| ---: | --- |
| 4-5 | module docstring, "computes silently missing flags" |
| 90-95 | `load_dataset` docstring |
| 138-141 | 4 × `flag([...], lambda x: False)` |
| 143-144 | 2 sympy imports, used only by 146-147 |
| 146-147 | `is_carmichael`, `is_lucas_prp` |
| 170 | `("is_powerful", bool)` in the `opt()` table |
| 178-180 | `arithmetic_class` |
| 187-189 | `is_perfect`, `is_abundant`, `is_deficient` |
| 191-202 | the prime sieve survives **only** for twin/cousin/sexy; with them gone the sieve, `_fibonacci` and `_lucas` all go |

### `metrics.py`

| lines | what |
| ---: | --- |
| 21 | `from sympy import isprime` — used only at 84-86 |
| 41-45 | `_seq_sets` — dead once 87-88 go |
| 84-86 | the three twin/cousin/sexy rows; the only readers of `r["is_prime"]` |
| 87-88 | `is_fibonacci`, `is_lucas` |
| 101 | `if k == "arithmetic_class"` |
| 108-112 | the 15-name bool block |

`metrics_for` must still cover every remaining carrier column — `_append_rows`
concatenates per key it is handed (`filter_engine.py:342-347`) and
`selftest._ragged_columns` is the check that sees a shortfall.

### `filter_engine.py`

| lines | what |
| ---: | --- |
| 45-48 | **the comment that justifies the 15-class removal**, pointing at `is_carmichael` as a surviving route. It becomes false and goes with them |
| 51 | `class_Primes` said `is_prime` |
| 943 | `focus_expression` docstring, `is_carmichael` example |
| 1181 | `rank_within` docstring, `rank_in(K, is_semiprime, True)` |
| 1341-1345 | 5 direct namespace entries |
| 1348-1351 | 12 loop entries |
| 1355 | `arithmetic_class` |

After this the namespace holds no `is_*` name, so `reserved_rule_names()` stops
reserving them and `is_prime` becomes a legal user-dataset field name. Intended.

### `rule_help.py`

| lines | what |
| ---: | --- |
| 61-62 | `arithmetic_class` `COLUMN_DOCS` entry |
| 71-88 | 17 `COLUMN_DOCS` entries |
| 106 | `FUNCTION_DOCS` `rank_in` prose |
| 123 | `COMPARATIVE_NOTE` prose |
| 148 | `LANGUAGE_NOTES` quotes `arithmetic_class == 'prime'` |
| 176 | `EXAMPLES` `not is_prime and not is_semiprime` |
| 377-386 | `EXAMPLES` × 5 |

Every `EXAMPLES` entry is evaluated and must **select something**
(`selftest.py:1150-1160`), so the six predicate examples are rewritten to macro
syntax, not deleted. A macro expands in argument position (`_transform`, line
1161): `rank_in(K, semiprime(), True)` and `next_gap(squarefree())` both
evaluate — verified.

### `vispy_canvas.py` — inspector tags

Lines 1301-1311 read `d["is_prime"][idx]` etc. off the data dict. Replaced by
three tags computed from columns that survive:

| tag | after |
| --- | --- |
| `prime` | `K == 0` from `d["K"][idx]` |
| `semiprime` | `Omega == 2` from `d["Z"][idx]` |
| `square-free` | `omega == Omega` |
| ~~`carmichael`~~ | dropped — needs a loaded series, and a tags line that is 3 entries sometimes and 5 others times is a readout that changes with session state (`UI_RULES.md:620`) |
| ~~`lucas-PRP`~~ | dropped — same |

Still reachable as `in_series('carmichael')` when the file is loaded.

No other change here. The payload dict (`vispy_canvas.py:1314-1326`) keeps the
same keys, so `ui_main.py:1864` (`"tags: %s"`) and `_format_arithmetic`
(1328-1345, whose 12 keys are all surviving columns) are untouched.

### `ui_main.py`

| lines | what |
| ---: | --- |
| 1135 | rule-field placeholder text |

### `session_store.py`

Line 13, docstring prose: "cannot tell whether it came from `is_semiprime`".

### `macros/macros.json`

One entry added: `powerful`. Eight → nine. `macro_store.save()` rewrites the
defaults from the engine's table, so the file follows from the code.

## 5. Tests

### `tests/selftest.py`

| lines | what |
| ---: | --- |
| 41-52 | the perfect/abundant/deficient partition; `is_semiprime` and `is_squarefree` rules |
| 457, 464 | `is_prime`, `is_squarefree` feed the M1 identity check |
| 1298 | `sf = is_squarefree` is the set every comparative-query check runs on |
| 1369-1373 | three rules naming `is_semiprime` |
| 1484 | `highlight(is_prime)` |
| 1596-1630 | **the macro-truth table** — see below |
| 2106-2116 | `_metrics_match_generator` compares 6 `is_*` against `build_row` |
| 2125-2135 | `_series_row_ok` reads `is_prime`, `is_perfect`, asserts 13 keys exist |

**The macro-truth table is the real work.** Its stated purpose
(`selftest.py:1592-1595`) is that the carrier's own flags and the macro are two
independent derivations of one claim — and the carrier flags are what this task
deletes. The second derivation has to be rebuilt from a different column or a
hand-written form. §2.1 lists the route for each of the nine; all nine are
verified equal on the 1k carrier. The `powerful()` route is the
`prime_factorization` string, which the generator writes and is therefore a
genuinely different artifact from `n_over_rad` and `rad`.

`_defaults == sorted(set(_expected) | {"squarefree"})` at line 1622 becomes nine
entries, derived from the table rather than padded — the shape the check
already has.

### `tests/uitest_rulefield.py`

Lines 43-48 (`is_prime`), 175 (`is_twin_prime`).

### `tests/uitest_session.py`

Lines 44, 81, 104, 107, 136, 145 — `is_semiprime` in rule text and in the
asserted persisted text.

### `tests/uitest_fibre.py`

Lines 352, 435 — `is_semiprime`.

### `tests/uitest_rule_help.py`

Lines 137-154 read `COLUMN_DOCS` directly, so they follow the docs edit with no
change of their own.

### `tests/uitest_inspector.py` — no change

Checked: the payload at line 24-26 is synthetic with a hardcoded
`"tags": "square-free"`, and line 61 only asserts `rendered[6].startswith(
"tags: ")`. The payload keeps its keys, so both still hold.

## 6. Enforcers that fix the ordering

These fail loudly rather than drifting, so the edits they name land together.

| enforcer | pins |
| --- | --- |
| `selftest.py:1105` | `phantom = [k for k in COLUMN_DOCS if k not in ns]` — the namespace edit and the `rule_help` edit are one commit |
| `selftest.py:1100` | every namespace name is documented — nothing new enters undeclared |
| `selftest.py:1121-1132` | every documented column and every callable appears in the rendered help |
| `selftest.py:1136-1145` | every macro is listed with its call syntax and its escaped body |
| `selftest.py:1150-1160` | every `EXAMPLES` entry evaluates **and selects** |
| `uitest_rule_help.py:137-154` | the same from the UI side, plus `unreachable_columns` stays non-empty |
| `selftest.py:2138` `_ragged_columns` | `metrics_for` covers every carrier column |
| `dataset_generator.selftest` | row count, range, contiguity, `positive_K` |

## 7. Datasets

28 columns → 20. Removed: the 15 `is_*` and `arithmetic_class`.

| file | rows | current size |
| --- | ---: | ---: |
| `spectral_geometry_dataset_1k.csv` | 999 | 187 KB |
| `spectral_geometry_dataset_10k.csv` | 9,999 | 2.0 MB |
| `spectral_geometry_dataset_100k.csv` | 99,999 | 21 MB |
| `spectral_geometry_dataset_1m.csv` | 999,999 | 223 MB |

All four are tracked in git, so this is a ~246 MB diff. `DATASET_SCHEMA_WIP.md`
§3 makes it mandatory, and the `[locked]` rule is a habit here, not an enforcer —
nothing machine-checks that all four were renewed.

Order: extract the series **from the current 1m CSV first**, then change the
generator, then regenerate. That extraction is the last reader the sympy Lucas
test will have.

## 8. Outside `engine/`

AGENTS.md forbids edits outside `engine/` without an explicit request. Given.

`interactive_visualization/interactive_visualization.ipynb`:

| lines | what |
| ---: | --- |
| 68 | prose naming the `arithmetic_class` column |
| 120 | `BOOL_FLAGS = ("is_squarefree", "is_semiprime", "is_prime_power", "is_powerful")`; 200-202 coerce them |
| 248-252 | the JS filter predicates `F.sq[k]`, `F.sp[k]`, `F.pp[k]`, `F.pw[k]` — **these stay** |
| 405-408 | the payload's `sq` / `sp` / `pp` / `pw`, read off the CSV columns |
| 363-364, 370, 385 | `arithmetic_class` as the trace-partition key and `CLASS_COLORS` |
| 414 | legend title "arithmetic class (click to filter)" |
| 422 | `__CLASSES__` payload key list |
| 438 | `df.arithmetic_class.value_counts()` histogram |

Consequences of dropping the class partition:

- One trace instead of up to six. The checkbox filters all still work — the JS
  at 295-313 maps filtered booleans onto trace indices via `CLS`, and one trace
  is one index — so the real filtering is untouched.
- A one-entry legend titled "arithmetic class" is meaningless. Suppress the
  legend; `CLASS_ORDER` (101) and `CLASS_COLORS` (111) both go dead.
- The four booleans must be derived, since the notebook reads them from the CSV
  and never built them itself. `rad` and `n_over_rad` **survive** the schema
  change, so it is four lines of numpy on values the notebook already has:

  | payload key | derivation |
  | --- | --- |
  | `sq` | `Omega == omega` |
  | `sp` | `Omega == 2` |
  | `pp` | `omega == 1 and Omega > 1` |
  | `pw` | `n_over_rad % rad == 0` |

- `structural_type` (219-223) is already dead — written, never read — and sits
  in the block being edited. Not this task's job; flagging it.
- `.ipynb_checkpoints/` holds a stale copy with the same four reads. Left alone
  unless git tracks it.
- `interactive_visualization.html`, 7.5 MB, six occurrences each of the
  `sq`/`sp`/`pp`/`pw` traces. Regenerated by re-running the notebook.

The notebooks under `notebooks/` define their own local `is_prime(n)` and
`is_semiprime(n)` and never read the CSVs. No coupling. Leave alone.

## 9. Verification

```
cd engine
../.venv/bin/python dataset_generator.py --selftest
../.venv/bin/python main.py --selftest
../.venv/bin/python main.py --uitest
```

Boundary cases, before the 1m regeneration:

- `engine.data` has no `is_*` key and no `arithmetic_class` key
- `unreachable_columns(engine)` still non-empty and all real
- all nine macros evaluate and match their §2.1 route on 1k, 10k and 100k
- all seven `in_series(...)` calls resolve once the file is loaded from the
  Series popover, and the counts are §2.2
- `metrics_for` + `add_dataset` leaves `_ragged_columns` empty
- a loaded series survives a carrier switch — `carry_series`, not `add_dataset`
  (`filter_engine.py:413-427`)
