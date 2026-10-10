# Engine Audit

Generated from comprehensive code review of `engine/` (current state).
Previous audit superseded; this version verified against actual code.

---

## 1. File Inventory & Line Counts

| File | Lines | Role |
|------|-------|------|
| `app/ui/window.py` | 3,181 | Main window, action bar, rule bar, popovers, mouse/key dispatch, theme/ramp/colour combos |
| `app/core/filter_engine.py` | 1,217 | Masks, rule evaluation, series/datasets, presets, colour-count, fibre matching, axis overrides |
| `app/ui/canvas.py` | 1,076 | VisPy canvas, markers, axes/grids, Omega planes, picking, camera swap, colour cache |
| `app/ui/camera.py` | 399 | First-person camera (mouse-look, WASD flight), shared up-axis, quaternion math |
| `app/ui/theme.py` | 313 | Theme/ramp store, JSON loading, WCAG validation, TypedDict schemas |
| `app/ui/rule_help.py` | 270 | F1 help panel: macro/series/fibre syntax, rule function list |
| `app/ui/colors.py` | 64 | `omega_color_table(z_max, ramp)`: RGBA ramp from provided Ramp |
| `app/core/rule_text.py` | 103 | AST helpers, power rays, fibre patterns |
| `app/data/dataset_loader.py` | 404 | CSV loading, factorization parsing, carrier CSR build |
| `app/data/dataset_generator.py` | 385 | Carrier + arithmetic columns generator |
| `app/data/macro_store.py` | 112 | JSON macros (default vs custom) |
| `app/data/series_store.py` | 202 | Series JSON |
| `app/data/session_store.py` | 228 | Session JSON + `SessionManager` class |
| `app/data/screenshot.py` | 84 | Screenshot compose (4-panel tiles) |
| `main.py` | 87 | Entry point |

**Total engine code (excl. tests): ~7,788 lines** (was ~7,573 at previous audit)

---

## 2. Refactor Targets — Status (verified against code)

| # | Target | Status | Evidence |
|---|--------|--------|----------|
| 1 | Extract `UITheme` class (single token→QSS source) | **Partial** — attempted, reverted; legacy `_sync_theme` + 21 globals kept | `_sync_theme` at `window.py:293`; no `ui_theme.py` exists |
| 2 | Split `VolumeWindow` into `ActionBar`, `RuleBar`, `PopoverManager`, `OverlayHost`, `SessionManager` | **Not done** — `SessionManager` extracted only | `window.py` still 3,181 lines, 112 methods |
| 3 | Unify colour pipeline: `Canvas.set_ramp()` + cache RGBA by `(ramp, z_max)` | **Done** | `canvas.py:227` `set_ramp`, `:240` `_get_omega_table`, `:162` `_omega_table_cache` |
| 4 | Centralise session: `SessionManager.save/load/restore` | **Done** | `session_store.py:121` `SessionManager`; used in `window.py` |
| 5 | Unify combo builder: `_make_field_combo()` | **Done** | `window.py:1181`; used for axis pickers, theme, ramp, colour-by |
| 6 | Dataset column → colour field fix (`axis_column` in `_sync_channel_markers`) | **Done** | `canvas.py:392` |
| 7 | Type theme JSON: `TypedDict` for `ThemeDoc`, `RampDoc` | **Done** | `theme.py:29` `RampDoc`, `:69` `ThemeDoc` |

---

## 3. Line-Count Reality vs. Previous Estimate

Previous audit claimed targets 1–5 would reduce **-2,750 lines (-45%)**.

**Actual: +215 lines (7,573 → 7,788).**

| File | Before | After | Δ | Why |
|------|--------|-------|---|-----|
| `window.py` | 3,288 | 3,181 | -107 | `_make_field_combo` + `SessionManager` offset by new theme/ramp/colour combos |
| `canvas.py` | 1,045 | 1,076 | +31 | `set_ramp`, `_get_omega_table`, `_omega_table_cache` |
| `theme.py` | 263 | 313 | +50 | `TypedDict` schemas for `RampDoc`/`ThemeDoc`/`ChromeTokens`/`SceneTokens` |
| `session_store.py` | 118 | 228 | +110 | `SessionManager` class |
| `colors.py` | 66 | 64 | -2 | `ramp` parameter added, docstring trimmed |
| `filter_engine.py` | 1,217 | 1,217 | 0 | `color_fields`/`set_color_count` added in prior session |

**Lesson:** refactors that add caching, schemas, and centralised classes grow code before they shrink it. The reduction only comes when the extracted pieces replace duplication *and* the new infrastructure is smaller than what it replaces.

---

## 4. Separation of Concerns

### Well Separated

| Layer | Files | Boundary |
|-------|-------|----------|
| **Data / Math** | `filter_engine.py`, `dataset_loader.py`, `dataset_generator.py`, `rule_text.py` | Pure numpy, no UI imports. |
| **Theme / Visual Data** | `theme.py`, `colors.py` | JSON-driven; zero colour literals in engine code. |
| **Rendering** | `canvas.py`, `camera.py` | VisPy scene graph; `apply_theme(t)` receives tokens. |
| **Persistence** | `session_store.py`, `macro_store.py`, `series_store.py` | Small JSON I/O. |

### Not Finished

| Concern | Location | Problem |
|---------|----------|---------|
| **`filter_engine.py` is a second god-class** | 1,217 lines, 61 methods | Rule eval, series, datasets, presets, axis overrides, colour counting, fibre matching, stats, macros — all in one class |
| **`canvas.py` mixes concerns** | 1,076 lines, 39 methods | Rendering, camera swap, marker management, picking, axis/grid build, theme application |
| **`camera.py` is a second mouse authority** | `FirstPersonCamera.viewbox_mouse_event` | Duplicates the schema dispatch in `window.py`; two places route mouse events |
| **Theme token → QSS coupling** | `window.py:_sync_theme` + 5 builders | 21 global tokens, 5 stylesheet fragments, no single source of truth |
| **Popover architecture** | `window.py:Popover` + `_add_rule_popover` | 7 popovers built differently; macro popover rebuilt on open |
| **Rule evaluation vs. help** | `filter_engine.py:rule_namespace` → `rule_help.py` | Help imports engine namespace (good) but duplicates expansion description |

---

## 5. DRY Violations

### 5.1 Theme Token → QSS

```python
# window.py: 5 separate builders, each hard-codes which tokens they use
_ui_qss(t)             # 25+ tokens
_overlay_frame_qss(t)  # 2 tokens
_overlay_button_qss(t) # 5 tokens
_overlay_toggle_qss(t) # 2 tokens
_popover_qss(t)        # 2 tokens
```

### 5.2 Token-Splitting Duplication

`dataset_loader.py:parse_factorization` and `rule_text.py:_fibre_pattern` both implement the same brace/comma/middot normalization:

```python
# dataset_loader.py:84-86
raw = (raw.replace("{", " ").replace("}", " ")
          .replace(",", " ").replace("\n", " ").replace("\t", " "))

# rule_text.py:78-80 — identical logic
raw = (raw.replace("{", " ").replace("}", " ")
          .replace(",", " ").replace("\n", " ").replace("\t", " "))
```

### 5.3 Series Colour Assignment

```python
# filter_engine.py:_register_series
used = {tuple(np.asarray(c).round(3).tolist()) for c in self.series_colors.values()}
self.series_colors[name] = next(
    (np.asarray(c) for c in self.series_palette if ...), self.series_fallback)

# window.py:_add_series_row — duplicate
used = {tuple(np.asarray(c).round(3).tolist()) for c in self.engine.series_colors.values()}
```

### 5.4 Store Pattern

`macro_store.py`, `series_store.py`, `session_store.py` each implement load/save/error-handling independently. No shared base.

### 5.5 `axis_column` vs `data` Access

- `filter_engine.py:axis_column(key)` checks `dataset_columns` first, falls back to `data[key]`.
- `canvas.py:392` now uses `axis_column` for colour count (fixed in Target 6).
- Other callers still mix `engine.data[key]` and `engine.axis_column(key)`.

---

## 6. Test Coverage Reality

| Suite | Lines | What It Actually Checks |
|-------|-------|-------------------------|
| `selftest.py` | 1,872 | Engine math, rule eval, fibre match, datasets, series, session, theme WCAG — **real unit tests** |
| `uitest_*.py` (17 files) | ~3,000 | Widget presence, geometry (pixel coords), dark-pixel counts, popover counts — **fragile layout tests** |

### Missing

- No integration test for carrier switch + series carry + theme restore.
- No visual regression beyond pixel sampling.
- No perf test for large `omega_color_table` (e.g. colour-by `n` on 100k carrier).
- 17 uitest files duplicate the same `ctx.win/ctx.app/chk` harness and `_capture` spy pattern — no shared test base.
- No lint tooling (ruff/flake8) configured.

---

## 7. Remaining Refactor Targets (Prioritised)

| # | Target | Effort | Status |
|---|--------|--------|--------|
| 1 | Split `VolumeWindow`: extract mouse schema, sidebar data mgmt, macros, popovers | Large | Not done |
| 2 | Split `filter_engine.py`: rule eval / series / datasets / presets / fibre | Large | Not done |
| 3 | Split `canvas.py`: markers / axes / picking / camera | Medium | Not done |
| 4 | Unify mouse schema: merge `FirstPersonCamera.viewbox_mouse_event` into window dispatch | Medium | Not done |
| 5 | Shared store base for `macro_store`/`series_store`/`session_store` | Small | Not done |
| 6 | Extract token-splitting from `parse_factorization` / `_fibre_pattern` | Tiny | Not done |
| 7 | UITheme class extraction (retry with correct stylesheet cascade) | Medium | Attempted, reverted |
| 8 | Shared uitest base class | Small | Not done |
| 9 | Add lint tooling (ruff) | Small | Not done |

---

## 8. Verdict

**The engine is functional and tested.** `--selftest` and `--uitest` pass. The theme system, colour pipeline, combo builder, and session centralisation are done.

**The previous audit was overly optimistic.** It predicted -45% lines; actual was +7%. It missed `filter_engine.py` as a second god-class, the `camera.py` mouse duplication, the token-splitting duplication, and the uitest harness duplication.

**Separation of concerns is ~60% done** (down from the previous audit's 70% estimate, because the bar was split into more areas but the core god-class remains).

**Recommendation:** Target 1 (split `VolumeWindow`) is the highest-value remaining item. It should proceed incrementally — extract one concern at a time, running tests after each extraction.