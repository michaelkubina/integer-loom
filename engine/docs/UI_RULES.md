
# Engine UI Rules

## Scope

These rules govern the engine UI under `engine/`, including `main.py`, `app/ui/window.py`, `app/ui/canvas.py`, the action bar, rule bar, popovers, inspector, overlays, and view controls.

They do not govern notebooks or figures.

**Treat this document as a contract, not a suggestion.** Preserve existing behavior unless the task explicitly requires changing it. If a requested change conflicts with a rule, identify the conflict rather than silently breaking the rule.

For implementation traps and the reasons behind these rules, see `UI_ENGINE_NOTES.md`.

## 1. Sources of truth

- Keep each shared value or behavior defined in one authoritative place.
- Reuse existing constants, theme tokens, schemas, and mode definitions. Do not duplicate their values in widgets, stylesheets, tooltips, tests, or handlers.
- When behavior is table-driven, extend the table and its dispatch rather than creating a parallel implementation.
- A control must have a real, working purpose. Do not add controls that duplicate existing behavior or imply functionality that does not exist.
- Removed controls listed in `UI_ENGINE_NOTES.md` must remain absent unless the task explicitly reopens that decision.

## 2. Typography

- The engine UI uses the generic `monospace` family at 8 pt. Both are named in each theme's `.qss`, and the application font is set explicitly in `app/ui/window.py::set_theme` so a widget outside the stylesheet's reach resolves the same face.
- Do not specify a concrete font family or introduce role-specific sizes. Help headings are the sole permitted size exception.
- Vispy scene labels must use the concrete font resolved from the same generic Qt font, rather than Vispy's default font.
- Derive widths for text-dependent controls from the installed font's metrics. Do not hard-code widths that assume a particular label or font size.

## 3. Theme and control styling

- All UI colours come from the theme stylesheets under `data/themes/`, which `app/ui/theme.py` loads and applies with `app.setStyleSheet()`. Do not introduce colour literals into UI chrome, and do not build a stylesheet in Python.
- Preserve the supported themes: `dark` (default), `light`, `matrix`, and `outrun`. Each is one complete `.qss` with no substitution.
- Canvas scene colours are separate: they live in `{name}.scene.json` and are applied to the vispy canvas, because a stylesheet cannot reach the scene.
- **A type selector must match the widget it names.** `QFrame#barDivider` does not match a plain `QWidget`; build the widget the selector describes.
- Scope panel backgrounds by object name. **Never apply a blanket background rule to `QFrame`**, which can also style nested input fields and scroll areas.
- Interactive fields must look interactive: their fill differs from the panel, they have a visible border, and focus changes both border color and weight.
- Checkbox and radio indicators, disabled controls, and scrollbars must be styled consistently; do not let platform-default light-theme elements leak into the UI.
- **Fixed widths and heights stay in Python.** QSS `min-width`/`min-height` are content-box minimums that Qt adds the border to, so `min-width: 460px` renders 462 px. Sizes are `setFixed*`/`setMinimum*` calls, not stylesheet rules.

## 4. Popovers and hit testing

- A click inside a popover must not dismiss the popover.
- Do not compare `geometry()` with a point returned by `mapFromGlobal()`: they use different coordinate spaces. For a point mapped into a widget's own coordinates, test against `rect()`.
- Apply the same coordinate-space discipline to popover controls and trigger-button click-away handling.
- Popovers opened from the bottom rule bar must open upward, remain inside the available window cell, and preserve the configured `POPOVER_GAP`.
- Keep the existing five popover tools: Macros, Carrier, Datasets, Series, and Screenshot. Their contents, interactions, and styling must remain consistent with their respective responsibilities.
- Keep the three data pickers separate: carrier selection, user dataset selection, and series selection are different operations.
- Popover overlays must not intercept clicks intended for controls they cover or sit above.

## 5. Mouse interaction

`MOUSE_SCHEMA` in `app/ui/window.py` is the authoritative orbit-mode mouse contract:

| Input | Action | State changed |
|---|---|---|
| Left button + drag | Rotate the volume | `azimuth`, `elevation` |
| Wheel scroll | Stepped zoom | `scale_factor` |
| Wheel-button drag | Continuous zoom | `scale_factor` |
| Right button + drag | Pan | `center` |

- Keep dispatch, tooltips, help, and UI tests derived from the declared schema wherever applicable. Do not create a second mapping of gestures.
- Use Vispy's mouse-button IDs, not Qt's: `1` = left, `2` = right, `3` = wheel button. Wheel scrolling is a separate event with button ID `0`. IDs `4` and `5` (back/forward) are unbound.
- `Shift` + left-drag pans instead of rotating. Keep this override explicit and test both the override and the ordinary left-drag behavior.
- Orbit-mode camera bindings must remain disabled (`turntable.interactive = False`). Connect the engine's gesture handling to `canvas.events`, using `position="first"` so the schema owns the gesture before hover handling.
- A drag is computed from its press-time anchor, not by accumulating per-event movement. The result must not depend on how many move events the platform emits.
- Only one gesture owns a drag. Ignore competing button presses while the gesture is active; do not move the view when no relevant button is held. A new press must recover from a lost release.
- Stepped wheel zoom and continuous drag zoom are distinct behaviors with distinct constants. Both must respect `ZOOM_SCALE_MIN` and `ZOOM_SCALE_MAX` without overshooting and snapping back.
- The orbit schema must be inert in Free-Fly mode and work again when Regular mode returns.

## 6. View modes and keyboard

Regular and Free-Fly are distinct interaction modes, but they share the same world-up axis (`+z`).

| Input | Regular | Free-Fly |
|---|---|---|
| WASD | Pan the camera | Move through the scene |
| Arrow keys | Pan the camera | Strafe |
| Space / Shift | No action | Ascend / descend |
| Mouse | `MOUSE_SCHEMA` | Hold left to look; wheel dollies |
| F11 | Toggle mode | Toggle mode |
| Escape | No mode-specific action | Leave Free-Fly |

- The mode toggle must name the mode that is currently active: `Regular` or `Free-Fly`. The canvas's `is_fly` is the source of truth.
- F11 and the visible mode toggle must use the same transition path. Do not implement a separate keyboard-only mode switch.
- Construct the canvas with `keys=None`. Do not restore Vispy's `keys="interactive"` preset: it binds F11 to fullscreen and Escape to closing the canvas.
- The engine owns keyboard handling. Escape escalates in this order: leave Free-Fly, otherwise close an open popover, otherwise close the window.
- Normalize single-character key names in the engine. Vispy's Qt backend may deliver a pressed letter as an uppercase key name.
- WASD and arrow aliases must produce equivalent movements; opposing directions must be exact negatives. Pan directions are defined from the camera's travelling perspective, not the apparent direction the scene moves.
- Free-Fly look uses raw screen-pixel movement from `event.mouse_event.pos`, never scene-space `SceneMouseEvent.pos`.
- Free-Fly look is incremental across mouse moves, re-anchors its angles on each press, follows the declared `LOOK_DEG_PER_PX` rate, and clamps pitch to `MAX_ELEVATION_DEG`.
- Derive look signs using `_calibrate_look`; do not guess or hard-code signs based on an assumed camera orientation.
- Use `_quat_from_forward` as the single forward-to-quaternion mapping. Do not introduce a parallel conversion helper with different axis or handedness conventions.
- Keep the Free-Fly hint visible only in Free-Fly mode, using `FLY_HINT_TEXT`. It must be mouse-transparent and must not overlap the rule bar or inspector.

## 7. Layout, overlays, and labels

- The action bar and rule bar are separate controls with separate responsibilities.
- The rule bar stays centered and fixed-width so typing does not squeeze the input. Its status area expands and displays only the generated portion of the query; do not echo the typed rule.
- Keep the carrier, filtered, and highlighted counts in the framed lower-right count box. Highlighted points must be a subset of filtered points.
- Keep the inspector and Free-Fly hint in transparent overlay hosts. Lift them above the bottom rule bar; keep the inspector clear of the count box.
- Overlays must not resize the canvas or steal pointer events.
- Name view-snap buttons for the axes shown to the user: `Top X/Y`, `Side Y/Z`, `Front X/Z`, and `Default`. The labels and the camera orientations they invoke must agree exactly.
- Keep `VIEW_MODES`, `MOUSE_SCHEMA`, `MOUSE_SCHEMA_SUMMARY`, `MOUSE_PAN_ALIASES`, `FLY_HINT_TEXT`, font constants, and palette tokens as shared sources of truth.
- Stylesheet additions belong in the theme `.qss` files. When adding a widget type, style it there rather than calling `setStyleSheet` on the widget; the only exception is a genuinely per-instance value (the series swatch's colour, the HTML the help document renders).
- Keep the inspector payload consistent across view modes. Display the factors exactly once, as `fibre F(n)`.
- Focus/Context is a highlighting mode, not a different filter. The faint layer is `focus & ~highlight`, never `~focus`. Draw highlighted points in `marked_layer` alone so the underlying channel color cannot show through.
- A rejected rule must leave the last good rule and view intact. Preview parsing must not overwrite `engine.rule_text` with an unaccepted candidate.

## 8. Menus, macros, and screenshots

- The rule bar's five triggers remain in reading order: `Macros`, `Carrier`, `Datasets`, `Series`, `Screenshot`. Insert them immediately before the export button so export stays at the right end.
- Rebuild the macros menu from the current store whenever it opens. Engine macros are dimmed and cannot be edited or removed; custom macros can be edited and removed.
- Editing a custom macro loads its name and body into the appropriate fields and closes the menu. Removing one must update the registry, menu, and store file.
- The help `?` is a real button at the action bar's right end, below that bar. It must not be moved into the rule bar or reduced to an undocumented shortcut.
- Screenshots must use the canvas's own camera. Support the current view and the four-view composite: current view plus `Top X/Y`, `Side Y/Z`, and `Front X/Z`, arranged in reading order with a one-pixel gutter filled by the view background.
- Preserve PNG output, the correct handler wiring for each screenshot button, and the rule that cancelling a save dialog writes nothing and does not render.

## 9. Verification is part of the change

Before editing:

1. Read the relevant code, these rules, and the relevant sections of `UI_ENGINE_NOTES.md`.
2. Find the existing implementation and tests before introducing a new abstraction or behavior.
3. Identify the invariants the change could affect.

Before finishing:

1. Run `--uitest` for UI changes, plus relevant project tests.
2. Fix regressions rather than weakening or deleting checks to make them pass.
3. For new behavior, add a focused check that exercises the real wiring and catches the intended failure mode.
4. Make checks prove that they actually sampled the intended widgets, pixels, events, or states. A check that inspects nothing must fail, not pass.
5. Do not let test setup leak layout or widget state into later checks.
6. If a behavior cannot be verified headlessly, say so explicitly. Do not claim that it passed.
7. Report the change, the tests actually run, their outcomes, and any remaining verification limits.

A UI change is not complete merely because the code runs. It is complete when the contract is preserved, the relevant checks pass, and any untestable behavior is disclosed.
