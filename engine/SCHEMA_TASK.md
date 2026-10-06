# Schema task

Implement the decisions recorded in `DATASET_SCHEMA_DRAFT.md`. Tracked here because the
change spans the generator, the loader, the engine and the docs, and a task file is the
one place that is allowed to name all of them at once.

Status: done.

Out of scope: the fibre tool (sets, `fibre_store.py`, the Fibre popover, `in_fibre`
rule) retires in a separate task, after `fibre()` exists in the rule namespace.

## Schema decisions being implemented

| Decision | DRAFT ref |
| --- | --- |
| M1, M2 become generator columns; no longer engine-on-the-fly | §2 M1/M2 rows |
| sigma is required; the loader's sigma fallback is removed | §1, §2 sigma row |
| the loader synthesises nothing: `log_n, X, X_log, Y, Z` leave the table | §1 |
| `factorization` is the structured field: the string is the on-disk spelling, the loader deserialises it once into the CSR | §2 factorization row |
| axes map from dataset fields; a per-axis picker overrides any numeric field | §1 |
| `fibre(pattern, mode)` joins the rule namespace; wildcards `x^e` / `p^x` | §2 factorization row |

## Tasks

### 1. Generator (`dataset_generator.py`)

- `core_row` emits `M1` and `M2` floats: `M1 = sum(e_i * ln p_i)`, `M2 = sum(e_i * (ln p_i)^2)` for each `(p, e)` in `exps`.
- `COLUMNS` (`:39`) gains `"M1", "M2"`, after `number_of_prime_power_factors` / before `prime_factorization` — order irrelevant, one list.
- Selftest golden pins: `M1(12) = 2.4849066497880004`, `M2(12) = 2.167854988648985`.
- Regenerate all four datasets (`DRAFT §1` `[locked]`: any schema change renews all four).

### 2. Loader (`dataset_loader.py`)

- Read `M1`, `M2` columns like the rest of the optional-int/float block (`:118-136`).
- Delete the axis synthesis block `:151-157` (`log_n`, `X`, `X_log`, `Y`, `Z`, `n_rows`).
- Delete the sigma fallback `:138-139`; move `sigma` from "optional, fallback" to required — `perfect()/abundant()/deficient()` now read the column or the column is missing. Update `EXPECTED` (`:16`) if sigma is to be a hard requirement, and the `Two silent fallbacks` note in WIP §1.
- Deserialise `factorization` once at load into the CSR `(offsets, primes, exps)`; keep the string list separate for per-hover display. This replaces `filter_engine._parse_fibres`.
- Docstring `:3-7` rewritten: no more "pre-computes the spatial axes".

### 3. Engine (`filter_engine.py`)

- `axis_column` (`:1600`): delete the `M1`/`M2` branch (`:1613`), the `log_n` branch (`:1615`), and the `Omega` branch reading `d["Z"]` (`:1637`) — the `d[key]` float fallback (`:1639`) covers them once the columns exist. `M1`, `M2`, `Omega`, `omega` are then plain columns; only the `K` branch stays.
- `rule_namespace` (`:1322`): `"Omega": d["Omega"]` instead of `d["Z"]` (`:1339`); drop `"log_n"` (`:1341`); add `"M1": d["M1"]`, `"M2": d["M2"]`; add `fibre(pattern, mode)`.
- Remove `moments()` (`:1565`) and `moment_column` (`:1593`); the moment identity is pinned against the columns in the selftest instead.
- `omega_range = int(d["Omega"].max())` (`:276`, `:354`).
- `PRESETS` (`:123`): keep `(("M1","K","M2"), ...)`; the Separation view becomes `(("M1","K","Omega"), ("ln n","K(n)","Omega"), ...)` — its x is M1 and the *label* stays "ln n". Add per-axis override: an axis key may be replaced by any numeric field before `coordinates()`.
- New `fibre(pattern, mode)`: parse tokens with the existing `parse_factorization` grammar (`:142`), adding wildcards — `x^e` (any prime with exact exponent `e`) and `p^x` (exact prime, any exponent ≥ 1); modes `starts` / `ends` / `contains` / `ray` reuse the semantics `set_fibre` documents (`:438-482`) but mask straight off the CSR.

### 4. UI (`ui_main.py`)

- Per-axis pickers: three combo boxes (X/Y/Z) offering every numeric field; presets still select all three; changing one overrides that axis on the active preset.
- Mode buttons and the number keys keep driving `set_preset`.

### 5. Periphery

- `metrics.py`: delete the synthesised axis aliases `log_n, X, X_log, Y, Z` (`:86-90`) — the loader emits none, so an appended series must not either. `M1`/`M2` flow through automatically from `core_row` via the transposing loop, which is also how coverage stays exact.
- `rule_help.py`: drop the `log_n` doc entry (`:40`) and the `X/X_log/Y/Z` view-alias block (`:444-454`); add docs for `M1`, `M2`, `fibre(...)`.
- `session_store.py:70`: the `n_rows` skip **stays** — `n_rows` is engine bookkeeping (a scalar the engine recomputes at `filter_engine.py:349`), not a carrier column for the export to carry. Only the *loader* stops synthesising it.

### 6. Tests

- `data["Z"]` → `data["Omega"]`; `data["log_n"]` → `data["M1"]` across `selftest.py`, `tests/uitest_*.py`, and the hover tags in `vispy_canvas.py:1310-1311`.
- `moments()` refs → `M1`/`M2` columns: `selftest.py:229`, `:289`, `:320-341`, `:455`, `:504-510`; `vispy_canvas.py:1316` reads `m1, m2 = engine.moments()` for the hover — rewrite against `axis_column("M1")` / `axis_column("M2")`.
- `_series_row_ok` coverage tuple (`selftest.py:2150-2154`): drop `X_log`, `Y`, `Z`; add `M1`, `M2`.
- `data["n_rows"]` (`selftest.py:23`, `:43`): replaced by `len(engine.n)` — the loader no longer ships the scalar (the engine recomputes it on merge only, `filter_engine.py:349`).
- Identity pin `selftest.py:320-341`: stored `M1` column vs `np.log(n)` within ~2 ulp (single route now).
- Fibre `uitests`: rewrite the `fibre(...)` rule against the same expected members.

### 7. Docs (this task's own record)

- `DATASET_SCHEMA_DRAFT.md` and `DATASET_SCHEMA_WIP.md` updated to match (done with this task file).
- `SCHEMA_TASK.md` status flips to done when the suite passes.

## Verification

- `python dataset_generator.py --selftest` — golden M1/M2, ascending-order pin, row/range/contiguity.
- Loader `probe`/`load` on all four datasets; a file without `sigma` now reports missing.
- Engine selftest + full `tests/` suite.
- Rule smoke: `fibre('2^2 3^2','starts')`, `fibre('x^2 3^2','starts')`, `fibre('2^x 3^2','starts')` select the expected members.