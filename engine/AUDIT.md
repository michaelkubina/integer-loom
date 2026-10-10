# Engine Audit

Generated from comprehensive code review of `engine/` (current state).

---

## 1. File Inventory & Line Counts

| File | Lines | Role |
|------|-------|------|
| `app/ui/window.py` | 3,288 | Main window, action bar, rule bar, all popovers, mouse/key dispatch, session restore, theme/ramp switching, carrier/dataset/series management |
| `app/core/filter_engine.py` | 1,217 | Boolean masks, rule evaluation, series/datasets, view presets, colour-count machinery, fibre matching, axis overrides |
| `app/ui/canvas.py` | 1,045 | VisPy canvas, marker uploads, axis/grid rendering, Omega planes, hover picking, camera switching (turntable ↔ free-fly) |
| `app/ui/camera.py` | 399 | First-person camera (stable mouse-look, WASD flight), shared up-axis (`+z`), quaternion math |
| `app/ui/theme.py` | 263 | Theme/ramp store, JSON loading, WCAG validation, active theme/ramp globals |
| `app/ui/rule_help.py` | 270 | F1 help panel: macro/series/fibre syntax, rule function list |
| `app/ui/colors.py` | 66 | `omega_color_table(z_max)`: builds RGBA ramp from active theme |
| `app/core/rule_text.py` | 103 | AST helpers for `filter()`/`highlight()`, power rays, fibre patterns |
| `app/data/dataset_loader.py` | 404 | CSV loading, factorization parsing, carrier CSR build |
| `app/data/dataset_generator.py` | 385 | Carrier + arithmetic columns generator (spectral_geometry_dataset) |
| `app/data/macro_store.py` | 112 | JSON macros (default vs custom) |
| `app/data/series_store.py` | 202 | Series JSON (user-named integer lists) |
| `app/data/session_store.py` | 118 | Session JSON (theme, ramp, color_count, datasets, rule, carrier) |
| `app/data/screenshot.py` | 84 | Screenshot compose (4-panel tiles) |
| `main.py` | 87 | Entry point, offscreen setup |

**Total engine code (excl. tests): ~7,573 lines**

**Tests:** 19 test files, ~4,200 lines (`uitest_*.py`, `selftest.py`)

---

## 2. Separation of Concerns

### Well Separated

| Layer | Files | Boundary |
|-------|-------|----------|
| **Data / Math** | `filter_engine.py`, `dataset_loader.py`, `dataset_generator.py`, `rule_text.py` | Pure numpy, no UI imports. Serialization only at load/save. |
| **Theme / Visual Data** | `theme.py`, `colors.py` | JSON-driven. `theme.active()` single source for all colours. Zero colour literals in engine code. |
| **Rendering** | `canvas.py`, `camera.py` | VisPy scene graph. `canvas.apply_theme(t)` receives tokens; no QSS. |
| **Window / Input** | `window.py` | Qt widgets, mouse/key schema, popovers. Delegates math to engine, rendering to canvas. |
| **Persistence** | `session_store.py`, `macro_store.py`, `series_store.py` | Small JSON I/O, no logic. |

### Not Finished (Separation Gaps)

| Concern | Location | Problem |
|---------|----------|---------|
| **Theme token → QSS coupling** | `window.py:_sync_theme`, `_ui_qss`, `_overlay_*_qss` | 21 global token strings rebuilt on every theme switch; stylesheet fragments duplicated across 5 builders (`_ui_qss`, `_overlay_frame_qss`, `_overlay_button_qss`, `_overlay_toggle_qss`, `_popover_qss`). Any new widget type needs edits in 5 places. |
| **Colour pipeline split** | `colors.py:omega_color_table` → `canvas.py:_sync_channel_markers` → `VolumeCanvas.refresh` | Ramp fetched from `theme.active_ramp()` inside `colors.py` (hidden dependency). Canvas caches `_color_key`/`_color_max` but **recomputes full RGBA table every refresh** (up to ~100k rows for fields like `n`, `phi`, `tau`). |
| **Session restore scattered** | `window.py:_restore_session`, `_apply_session_theme`, `_apply_session_datasets`, rebind block (~line 3070) | Four separate functions touch the same state; carrier-switch rebind duplicates `_sync_theme_controls` logic. |
| **Popover architecture** | `window.py:Popover`, `_add_rule_popover`, `_toggle_popover`, `_show_popover` | Five rule-bar popovers + macro popover + screenshot popover, all built differently. Macro popover rebuilt on open; others reused. |
| **Series/dataset colour assignment** | `filter_engine.py:_register_series` + `window.py:_add_series_row` | Engine owns palette; window assigns colours on row creation. Duplicate logic for "next unused palette colour". |
| **Mouse schema** | `window.py:MOUSE_SCHEMA`, `_bind_mouse_schema`, `_on_schema_*` | Declared once but dispatch spread across 5 methods. Free-fly camera handled by separate `FirstPersonCamera` with its own mouse event override. |
| **Rule evaluation vs. help** | `filter_engine.py:evaluate_rule`, `rule_namespace` | Help screen imports `filter_engine` to read `rule_namespace()` (good), but duplicates macro expansion logic description. |

---

## 3. DRY Violations

### 3.1 Theme Token → QSS (Largest)

```python
# window.py: 5 separate builders, each hard-codes which tokens they use
_ui_qss(t)            # 25+ tokens
_overlay_frame_qss(t) # 2 tokens (panel_bg, border)
_overlay_button_qss(t)# 5 tokens
_overlay_toggle_qss(t)# 2 tokens
_popover_qss(t)       # 2 tokens
```

Every new chromatic widget type → edit 5 functions.  
**Fix**: Single declarative map `{selector: {prop: token}}` → one builder.

### 3.2 Colour Pipeline

- `omega_color_table(z_max)` in `colors.py` imports `theme` internally (hidden dependency).
- Called from `canvas.py:_sync_channel_markers` inside `refresh()`.
- `_color_key`/`_color_max` cached per `refresh()` but **table always rebuilt**.
- For `color_count = "n"` (100k carrier) → allocates 100k×4 float64 = **3.2 MB every refresh**.

### 3.3 Series Colour Logic

```python
# filter_engine.py:_register_series
used = {tuple(np.asarray(c).round(3).tolist()) for c in self.series_colors.values()}
self.series_colors[name] = next(
    (np.asarray(c) for c in self.series_palette if ...),
    self.series_fallback
)

# window.py:_add_series_row (duplicate)
used = {tuple(np.asarray(c).round(3).tolist()) for c in self.engine.series_colors.values()}
color = next((c for c in self.engine.series_palette if ...), self.engine.series_fallback)
```

### 3.4 Axis Picker / Colour-by Combo Construction

```python
# Axis pickers (window.py ~828-856)
combo = QComboBox()
combo.addItem("preset", None)
for key in fields: combo.addItem(key, key)
combo.setFixedWidth(84)
combo.currentIndexChanged.connect(...)

# Colour-by combo (window.py ~935-950) — same pattern, copy-pasted
combo = QComboBox()
for key in self.engine.color_fields(): combo.addItem(key, key)
combo.setFixedWidth(84)
combo.currentIndexChanged.connect(...)
```

### 3.5 Session Save / Restore

```python
# _save_session (window.py ~1895)
extra = { "theme": ..., "ramp": ..., "color_count": ... }

# _restore_session (window.py ~1830) — manual per-field
if "color_count" in doc: engine.set_color_count(...)
if "preset_idx" in doc: engine.set_preset(...)
# rebind block (3070) re-does colour_count with fallback
```

### 3.6 `axis_column` vs `data` Access

- `filter_engine.py:axis_column(key)` checks `dataset_columns` first, falls back to `data[key]`.
- `focus_statistics` uses `axis_column` for preset columns **but** `color_count_max` uses `axis_column`, while `_sync_channel_markers` in canvas does `engine.data[engine.color_count_key()]` directly (bypasses `axis_column`, breaks if colour field is a dataset column).

---

## 4. Architectural Debt

| Area | Debt | Impact |
|------|------|--------|
| **Window size** | 3,288 lines, 60+ methods | Single god class. Hard to test, hard to change. |
| **Canvas-Engine coupling** | Canvas calls `engine.coordinates()`, `engine.focus_mask()`, `engine.rule_namespace()` | Canvas knows rule internals. |
| **Theme globals** | 21 `UI_*` module globals in `window.py` + `theme.py` `_ACTIVE`, `_RAMP_OVERRIDE` | Mutable global state; tests must reset order. |
| **Canvas.refresh() does too much** | Coordinates, filter, markers, Omega planes, axis labels, hover cache invalidation | Any change risks visual regression; no granular invalidation. |
| **No typed config** | JSON themes/ramps validated at load, but schema not expressed in code | Typos in JSON only caught at startup. |
| **Pick projection cached on camera** | `canvas._pick_gen`/`_pick_cache` | Works but opaque; not invalidated on theme/size change (only camera). |

---

## 5. Test Coverage Reality

| Suite | What It Actually Checks |
|-------|-------------------------|
| `selftest.py` (1,872 lines) | Engine math, rule eval, fibre match, dataset load, series, session, theme store WCAG, contrast — **real unit tests**. |
| `uitest_*.py` (17 files, ~3,000 lines) | Widget presence, geometry (pixel coordinates), dark-pixel counts, popover counts, bar area membership — **fragile layout tests**, not behaviour. |
| **Missing** | No integration test for: carrier switch + series carry + theme restore; no visual regression beyond pixel sampling; no perf test for 100k+ `omega_color_table`. |

---

## 6. Concrete Refactor Targets (Prioritised)

| # | Target | Effort | Gain |
|---|--------|--------|------|
| 1 | **Extract `UITheme` class** — single source for token→QSS, replace 5 builders + 21 globals | Medium | Theme changes in one place; new widgets auto-styled |
| 2 | **Split `VolumeWindow`** — `ActionBar`, `RuleBar`, `PopoverManager`, `OverlayHost`, `SessionManager` | Large | Each <500 lines; testable in isolation |
| 3 | **Unify colour pipeline** — `Theme.active_ramp()` → `Canvas.set_ramp(ramp_obj)` → cache RGBA table keyed by `(ramp, z_max)` | Small | Removes hidden `theme` import in `colors.py`; avoids realloc on every refresh |
| 4 | **Centralise session** — `SessionManager.save/load(state_dict)` with schema | Small | Removes 4 scattered restore functions |
| 5 | **Unify combo builder** — `_make_field_combo(fields, current, width, tooltip, on_change)` | Tiny | DRY axis pickers, colour-by, future pickers |
| 6 | **Dataset column → colour field fix** — `_sync_channel_markers` must use `engine.axis_column(key)` | Tiny | Colour-by dataset columns currently broken |
| 7 | **Type theme JSON** — `TypedDict`/`dataclass` for `ThemeDoc`, `RampDoc` | Tiny | IDE support; catch schema drift |

---

## 7. Line-Count Reduction Estimate

If targets 1–5 executed:

| File | Current | After | Δ |
|------|---------|-------|---|
| `window.py` | 3,288 | ~1,200 | -2,088 |
| `theme.py` + QSS builders | ~500 | ~200 | -300 |
| `canvas.py` | 1,045 | ~800 | -245 |
| `filter_engine.py` | 1,217 | ~1,100 | -117 |
| **Total** | **~6,050** | **~3,300** | **~2,750 (-45%)** |

Tests would shrink proportionally (uitest geometry checks removed/replaced).

---

## 8. Verdict

**Separation of concerns is ~70% done.** The math/UI/rendering layers exist and mostly respect boundaries. The remaining 30% is concentrated in:

1. **Window** — a 3.3k-line god class mixing layout, input, session, theme, carrier management.
2. **Theme→QSS** — 5 builders, 21 globals, no single source of truth.
3. **Colour pipeline** — hidden deps, realloc on refresh, dataset-column blind spot.
4. **Session** — 4 restore paths, rebind duplication.

**Not DRY:** theme tokens, combo builders, series colour pick, session fields, dataset column access.

**Recommendation:** Do not add features. Execute targets 1–5 above. The engine is small enough that a focused refactor pays off in weeks, not months.