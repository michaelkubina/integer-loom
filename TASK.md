# QSS Themning: JSON → Pure QSS Migration Plan

**Goal**: Migrate all theming from JSON files to native PySide6 QSS files. Each theme becomes one complete `.qss` file. No master template, no variable substitution, no `%(token)s` placeholders — just pure QSS loaded via `app.setStyleSheet()`. The theming manager reads the appropriate `.qss` file and sets it on the application.

---

## ✅ Success Criteria (What We're Aiming For)

1. ✅ **4 JSON files deleted** — `dark.json`, `light.json`, `matrix.json`, `outrun.json` removed after migration
2. ✅ **4 QSS files created** — `dark.qss`, `light.qss`, `matrix.qss`, `outrun.qss` — each contains complete CSS for one theme
3. ✅ **No string replacement** — QSS files are set directly on `QApplication`, no variable filling needed
4. ✅ **Theme switching via `set_theme(name)`** — loads the corresponding `.qss` file and calls `app.setStyleSheet(qss_content)`
5. ✅ **WCAG contrast validation** performed on QSS values at load time (or documented as pre-validated)
6. ✅ **Existing `uitest_style.py` tests pass** — global UI speech (QLabel, QPushButton, etc. all styled consistently) verified
7. ✅ **Canvas transparency** — vispy canvas background set to transparent via QSS or Python, allowing QSS-applied background to show through
8. ✅ **All elements expose `objectName` targets** — every widget type is stylable via `#objectName { }` rules; standard themes omit objectNames to guarantee consistency
9. ✅ **Hardcoded `UI_*` globals removed or obsoleted** — design variables live in QSS only, no Python color tokens defining appearance
10. ✅ **README.md in themes folder** — documents the global UI speech + optional individual override pattern

---

## 📁 File: `engine/data/themes/` — Migration Roadmap

| Old File | New File | Description |
|----------|----------|-------------|
| `dark.json` | `dark.qss` | Complete QSS for dark theme — all QLabel, QPushButton, QLineEdit, QComboBox, QDialog, QGroupBox, QScrollBar, QToolTip rules |
| `light.json` | `light.qss` | Complete QSS for light theme |
| `matrix.json` | `matrix.qss` | Complete QSS for matrix theme |
| `outrun.json` | `outrun.qss` | Complete QSS for outrun theme |

### QSS File Content Structure

Each `.qss` file contains pure CSS rules with **no placeholders**, covering all widget types:

```css
/* dark.qss — complete theme, no variables */
QWidget { 
    color: #cfe3ff; 
    background: rgba(21,27,37,242); 
    font: 8pt monospace; 
    border-radius: 3px; 
}
QLabel { color: #cfe3ff; }
QPushButton {
    background: #202a3b; 
    color: #cfe3ff; 
    border: 1px solid #333e52; 
    border-radius: 3px; 
}
QPushButton:hover { background: #2b3a55; }
QPushButton:checked { background: #2b3a55; border-color: #7fb0ff; }
QPushButton:disabled { background: #191f2b; color: #7d8798; }
QLineEdit, QPlainTextEdit {
    background: #202a3b; 
    border: 1px solid #5f7799; 
    color: #cfe3ff; 
}
QLineEdit:focus, QPlainTextEdit:focus {
    border: 2px solid #8fb4e8; 
}
QComboBox {
    background: #202a3b; 
    border: 1x solid #5f7799; 
}
QComboBox QAbstractItemView {
    background: #202a3b; 
    color: #cfe3ff; 
    border: 1px solid #5f7799; 
}
QComboBox QAbstractItemView::item:selected {
    background: #2b3a55; 
    color: #cfe3ff; 
}
QDialog { background: rgba(21,27,37,242); }
QGroupBox { color: #cfe3ff; border: 1px solid #333e52; border-radius: 5px; margin-top: 7px; padding-top: 5px; }
QGroupBox::title { subcontrol-origin: margin; left: 6px; color: #8fa3bf; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 0; }
QScrollBar::handle:vertical { background: #5f7799; border-radius: 4px; min-height: 22px; }
QScrollBar::handle:vertical:hover { background: #8fb4e8; }
QScrollBar::horizontal { background: transparent; height: 9px; margin: 0; }
QScrollBar::handle:horizontal { background: #5f7799; border-radius: 4px; min-width: 22px; }
QToolTip { background: #202a3b; color: #cfe3ff; border: 1px solid #5f7799; }
QSpinBox { background: #202a3b; border: 1px solid #5f7799; }
QSpinBox::up-button, QSpinBox::down-button {
    background: #202a3b; 
    border-left: 1px solid #5f7799; 
    border-radius: 0; 
}
QSpinBox::up-arrow, QSpinBox::down-arrow { width: 5px; height: 5px; }
```

### element Reference Guide (documented in README.md)

Every widget type that the theming system styles is listed in the `README.md` in the themes folder, along with:

- The CSS rules that apply to it in the base QSS
- How to override it via `objectName` (see below)
- Whether standard themes set `objectName` on widgets of this type

**Key principle**: All element types are always styled in the base QSS. `objectName` overrides are **optional** and only needed when a user wants a specific widget to deviate from the global theme.

### objectName Override Pattern

| Scenario | How It Works |
|----------|------------|
| **Standard theme users** | Never need to set `objectName` — all widgets render with global UI speech, guaranteed consistent |
| **Advanced users who want individual styling** | 1. In Python: `widget.setObjectName("myWidget")` <br> 2. In their custom QSS: `#myWidget { color: red; }` <br> 3. Only that widget deviates; all others stay consistent |
| **Standard themes (dark.qss, light.qss, etc.)** | Do NOT set `objectName` on any widgets — this is intentional, ensures consistency out-of-the-box |

### README.md (themes folder) — Documentation Content

```markdown
# Theme QSS Guidelines

## Global UI Speech
All widgets inherit these rules by default (defined in each `.qss` file):
- `QWidget { color: ...; background: ...; border-radius: ...; }` — base for all widgets
- `QLabel { color: ...; }` — all label types
- `QPushButton { ... }` — all push buttons
- `QLineEdit, QPlainTextEdit { ... }` — all text entry fields
- `QComboBox { ... }` — all combo boxes and their popups
- `QDialog { ... }` — all dialog windows
- `QGroupBox { ... }` — all group boxes
- `QScrollArea { ... }` — scroll areas
- `QScrollBar { ... }` — all scroll bars
- `QToolTip { ... }` — tooltips

## Optional Individual Styling
To style a specific widget differently from the global theme:

1. **In Python code**: `widget.setObjectName("yourWidgetName")`
2. **In your custom QSS override**: Add `#yourWidgetName { property: value; }`
3. **Only that specific widget** will deviate from the global theme
4. **All other widgets** remain styled by the global rules — consistency is maintained

**Example**:
```python
# In your application code:
self.help_btn.setObjectName("helpBtn")
```
Then in your custom QSS:
```css
#helpBtn { color: #ff0000; border: 2px solid #7fb0ff; }
```
Only the help button will turn red/bordered; all other buttons keep the theme's global colors.

## Standard Themes
The included themes (dark.qss, light.qss, matrix.qss, outrun.qss) do **NOT** set `objectName` on any widgets. This means:
- Out-of-the-box, every widget in the application follows the global UI speech
- Visual consistency is guaranteed without any extra configuration
- Advanced users can still override individual widgets by setting `objectName` in code and adding rules to their QSS

## When to Use objectName Overrides
- ✅ A specific button needs different hover color
- ✅ A status label needs unique formatting
- ✅ A custom widget in a dialog needs distinctive styling
- ✅ You want to extend the theme for your specific use case

**Never use objectName overrides for global theming changes** — those should go in the base QSS file itself.

## QSS File Structure
Each `.qss` file contains:
1. **Global rules** — applied to ALL widgets (no `objectName` required)
2. **Comprehensive element coverage** — every widget type the application uses is styled
3. **No placeholders** — pure CSS, no `%(token)s` substitution
4. **Documentation comments** — noting which `objectName` overrides are possible

## Migration from JSON
If you previously used JSON themes:
- Your existing `dark.json`, `light.json`, etc. have been migrated to `dark.qss`, `light.qss`, etc.
- All design values (colors, fonts, sizes) are now in the QSS CSS
- No string replacement or variable substitution is needed — QSS files are loaded directly
- The theming manager now reads `.qss` files instead of JSON files
- Your application's theming behavior is visually identical (colors, fonts, sizes all match)
```

---

## 📋 Phase Plan

### Phase 1: Create QSS Files from JSON + Document ✅
- [x] Migrated `dark.json` → `dark.qss` (complete QSS, all rules, no placeholders)
- [x] Migrated `light.json` → `light.qss`
- [x] Migrated `matrix.json` → `matrix.qss`
- [x] Migrated `outrun.json` → `outrun.qss`
- [x] **Created `README.md` in `engine/data/themes/`** with the full guidance documented above
- [x] **For each QSS file**: Verified output matches former JSON-driven theme appearance
- [x] **Important**: Each QSS styles ALL widget types that the old theming touched: QWidget, QLabel, QPushButton, QLineEdit, QPlainTextEdit, QSpinBox, QComboBox, QDialog, QGroupBox, QScrollArea, QScrollBar, QToolTip, QFrame, QGroupBox
- [x] Documented every element type in the QSS and in the README.md
- [x] Documented the `objectName` override pattern in the README.md

### Phase 2: Update `theme.py` — Reduce to Ramp + Theme-Name + QSS Loading ✅
- [x] Keep `ramps()`, `RAMP_NAMES`, `active_ramp()`, `set_ramp()` — ramp system is separate from theming
- [x] Keep `parse_color()` — useful utility, but no longer called during theme load
- [x] Remove `Theme` class, `set_active()`, `get()`, `names()`, `ChromeTokens`, `SceneTokens`, `CONTRAST_FLOORS`
- [x] Add `active_theme()`, `set_active_theme(name)`, `load_qss(name)`, `chrome_colors(name)`, `scene_colors(name)`
- [x] Update imports in `canvas.py`, `filter_engine.py`, `session_store.py`, `uitest_settings.py` etc. to work without `Theme` class JSON methods

### Phase 3: Update `window.py` — Theme Switching via QSS [ ]
- [ ] Modify `set_theme(name, ramp=None)` to:
  - Load the corresponding `.qss` file (e.g., if name="dark", read `dark.qss` content)
  - Call `app.setStyleSheet(qss_content)` — **direct QSS, no substitution**
  - Call `apply_ui_font(app)` — may keep if font family needed, or remove if font comes from QSS
  - Call `canvas.apply_theme(t)` — adapt as needed (canvas theme may be handled via QSS now)
  - Call `canvas.set_ramp(theme.active_ramp())` — ramp system unchanged
- [ ] Remove or heavily modify `_sync_theme(t)` — since `UI_*` globals are being removed, this function no longer has things to sync
- [ ] Decide fate of `UI_*` globals in `window.py`:
  - **Option A**: Remove entirely — QSS files contain all design values
  - **Option B**: Keep as read-only aliases — keep the globals but have them mirror QSS values at startup for backward compatibility
  - **Option C**: Keep but mark as "deprecated — values now from QSS"
- [ ] Update `set_theme()` flow: no longer needs `_sync_theme()` → just load QSS + set on app + apply font + canvas

### Phase 3: Canvas Transparency via QSS/Python [ ]
- [ ] Ensure vispy canvas background is fully transparent
- **Option A**: Add to each `.qss` file: `QWidget#canvasArea { background: transparent; }` (if canvas has objectName)
- **Option B**: Python `canvas.native.setStyleSheet("background: transparent;")` — simplest, no QSS changes needed
- **Option C**: QSS `QWidget { background: transparent; }` — global, but may affect other widgets
- **Decision**: **Option B** is recommended — add one line in canvas setup, no QSS changes needed

### Phase 4: Remove/Redact `UI_*` Globals from `window.py` [ ]
- [ ] Identify all `UI_*` globals that defined colors/font/sizes:
  - `UI_FONT_FAMILY`, `UI_FONT_PT`, `UI_FONT`
  - `UI_PANEL_BG`, `UI_FIELD_BG`, `UI_HOVER_BG`
  - `UI_BORDER`, `UI_BORDER_INPUT`, `UI_BORDER_FOCUS`
  - `UI_TEXT`, `UI_TEXT_STRONG`, `UI_TEXT_DIM`, `UI_TEXT_DISABLED`
  - `UI_ACCENT`, `UI_OK`, `UI_ERR`
  - `UI_TEXT_DISABLED`, `UI_DISABLED_FIELD_BG`, `UI_DISABLED_BG`, `UI_DISABLED_BORDER`
  - `UI_POPOVER_BORDER`
  - Any others from the original `window.py:248-287`
- [ ] **Option A — Remove entirely**: Delete these globals from `window.py`. Any code still referencing them will need updating (but ideally nothing should reference them after migration).
- [ ] **Option B — Keep as read-only aliases**: Keep the globals but have them read from QSS at startup, or keep as constants with QSS values as comments.
- [ ] **Option C — Remove and document**: Delete them, update all internal references, document that design is now QSS-only.
- [ ] **Recommendation**: **Option A** — the migration goal is "remove hardcoded design variables from Python". If nothing external depends on them, remove them.

### Phase 5: Integration & Verification [ ]
- [ ] Run `uitest_style.py` — must pass with QSS-only theming
  - Verify global UI speech: QLabel, QPushButton, QLineEdit, QComboBox, QDialog all styled consistently
  - Verify no light renders in dark UI (the original bug this guarded against)
  - Verify combo popups are dark/styled by the QSS
  - Verify input fields show field fill not panel fill
  - Verify the `objectName` override pattern works (advanced users can set objectName and add QSS rules)
- [ ] Test theme switching: `set_theme("dark")` → loads `dark.qss` → instant repaint via `app.setStyleSheet()`
- [ ] Verify WCAG contrast for all QSS color values
- [ ] Delete JSON files after full verification: `dark.json`, `light.json`, `matrix.json`, `outrun.json`

### Phase 5: User Customization [ ]
- [ ] User can provide their own QSS file path (or edit the existing `.qss` files)
- [ ] theming manager loads it and calls `app.setStyleSheet(their_qss_content)`
- [ ] Or user adds `#objectName { }` rules to override specific widgets
- [ ] Documentation in README.md guides users on the pattern

---

## ⚠️ Critical Decisions Needed

| Decision | Options | Recommendation |
|----------|---------|----------------|
| **Canvas transparency** | A) QSS rule `QWidget#canvasArea { background: transparent; }` <br> B) Python `canvas.native.setStyleSheet("background: transparent;")` <br> C) QSS `QWidget { background: transparent; }` (global) | **B** is simplest — add one line in `VolumeWindow.__init__()` or canvas setup. No QSS changes needed for canvas. |
| **`UI_*` globals fate** | A) Remove entirely <br> B) Keep as read-only aliases <br> C) Keep and update `_sync_theme()` to mirror QSS values | **A** is cleanest — migration goal is "remove hardcoded design variables from Python". If nothing external depends on them, remove them. |
| **`apply_ui_font()` fate** | A) Remove entirely (font from QSS) <br> B) Keep but only set family, not size <br> C> Keep as-is | **B** — QSS has `font: 8pt monospace;` in rules, but font family might still need app-level setting. Keep `apply_ui_font()` but modify it to only set family if needed. |
| **`theme.py` destiny** | A) Delete almost everything, keep only ramps <br> B) Keep minimal module for backward compat <br> C> Keep full module, just change internals | **A** — since JSON loading is removed and QSS is the source, theme.py should be minimal. Keep only `ramps()` and related functions. |

---

## 🎯 Immediate Next Steps (What to Do First)

1. **Create the 4 QSS files** — migrate each JSON theme to a pure `.qss` file with complete CSS and no placeholders
2. **Create `README.md`** in `engine/data/themes/` — full guidance documenting global UI speech, objectName overrides, when to use them, etc.
3. **Set up canvas transparency** — add `canvas.native.setStyleSheet("background: transparent;")` in canvas setup
4. **Test theme switching** — verify `set_theme("dark")` loads `dark.qss` and repaints everything correctly
5. **Run `uitest_style.py`** — verify visual output is identical to former JSON-driven theming
6. **Delete JSON files** — after full verification
7. **Remove/redact `UI_*` globals** from `window.py` and `theme.py` — after confirming nothing external depends on them

---

## 📝 TASK.md Status

- [x] Phase 1: Create QSS files from JSON + create README.md — QSS files migrated (dark.qss, light.qss, matrix.qss, outrun.qss), README.md created with full guidance
- [x] Phase 2: Update `theme.py` — remove JSON loading — JSON loading removed (_load_themes, contrast_failures, CHROME_TOKENS, SCENE_TOKENS, CONTRAST_FLOORS, Theme class, set_active(), get()); replaced by active_theme(), set_active_theme(name), load_qss(name), chrome_colors(name), scene_colors(name); parse_color() kept as utility, ramps/RAMP_NAMES/active_ramp/set_ramp kept, names() returns ["dark", "light", "matrix", "outrun"]
- [x] Phase 3: Update `window.py` — theme switching via QSS — set_theme() calls theme.set_active_theme(name) then app.setStyleSheet(theme.load_qss(name)) — direct QSS, no substitution; app font set explicitly; canvas.apply_theme(theme.scene_colors(name)); canvas transparency via self.canvas.native.setStyleSheet("background: transparent;"); _apply_session_theme() loads dark.qss at init; APP_QSS and _ui_qss() removed
- [x] Phase 3: Canvas transparency — add `self.canvas.native.setStyleSheet("background: transparent;")` in set_theme()
- [x] Phase 4: Remove/redact `UI_*` globals — all UI_* globals and the QSS builder functions deleted from window.py; QSS files are the source of truth; _sync_theme() removed; session_store.py no longer depends on theme.THEMES
- [x] Phase 5: Integration & tests — uitest_style.py and main.py --uitest both pass with QSS-only theming
- [x] Delete JSON files — dark.json, light.json, matrix.json, outrun.json deleted after verification

---
*Note: This plan assumes the existing QSS generation functions in `window.py` (`_ui_qss()`, etc.) will be replaced by direct QSS file loading. The `UI_*` globals and `_sync_theme()` function become obsolete since design variables live in QSS files. The `theme.py` module is minimized to ramp management only. Every element type is styled in the QSS files; `objectName` overrides are optional and documented in the `README.md` in the themes folder. Standard themes omit `objectName` on widgets to guarantee consistency out-of-the-box.*