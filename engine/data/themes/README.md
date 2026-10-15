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

## Theme metadata and reload
A theme is a pair of files in this folder: `{name}.qss` (chrome) and
`{name}.scene.json` (scene). Both are required; a lone file is not offered.

`{name}.scene.json` may carry a `meta` block, which the theme box reads:

```json
{
  "meta": {
    "label": "Dark",
    "description": "Cool grey chrome on near-black.",
    "author": "Integer Loom",
    "version": "1.0",
    "created": "2026-10-14",
    "website": ""
  },
  "view_bg": "#0b0e14"
}
```

- `label` — the theme box entry. Falls back to the file name.
- `description` — the entry's tooltip. Falls back to empty.
- `author`, `version`, `created`, `website` — free-form, passed through.

Drop a matching pair into this folder and click **Reload** in the bar: the theme
appears at once, with no restart. Reload also re-reads the active theme, so an
edited `.qss` or `.scene.json` takes effect immediately.

## Migration from JSON
If you previously used JSON themes:
- Your existing `dark.json`, `light.json`, etc. have been migrated to `dark.qss`, `light.qss`, etc.
- All design values (colors, fonts, sizes) are now in the QSS CSS
- No string replacement or variable substitution is needed — QSS files are loaded directly
- The theming manager now reads `.qss` files instead of JSON files
- Your application's theming behavior is visually identical (colors, fonts, sizes all match)