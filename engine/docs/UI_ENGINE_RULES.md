
# Engine UI — Implementation Notes

This document records non-obvious implementation constraints, known testing limits, and decisions that are expensive to rediscover.

For mandatory behavior, see `UI_RULES.md`. If code and documentation disagree, inspect the implementation and tests, determine whether behavior has intentionally changed, and update the documents together. Do not silently treat stale documentation as proof of current behavior.

## 1. Font resolution

The engine uses `monospace`, not a named installed font, so Qt can resolve the generic family to a platform-supported fixed-pitch face.

Font consistency depends on multiple paths working together:

- Each theme's `.qss` names both family and size in the rules that set them.
- `window.py::set_theme` sets the application font explicitly, with the Monospace style hint and fixed pitch, and runs on every theme change and at startup.
- Vispy scene labels do not use Qt's font resolution directly. Resolve the concrete face through the same Qt alias and apply it to the axis and grid `Text` visuals.
- Combo-box popup item views are effectively separate top-level surfaces. Their rules must specify both family and size.
- Help headings may be larger, but must retain the engine family and fixed-pitch behavior.

When measuring a text-dependent width, use `QFontMetrics(widget.font()).horizontalAdvance(label)` or the equivalent measurement of the actual installed font. A width that worked for an old label may clip a longer label and falsely suggest a font problem.

## 2. Theme and stylesheet scope

Theme stylesheets live under `data/themes/`; `app/ui/theme.py` loads them and applies them with `app.setStyleSheet()`. The shipped themes are `dark`, `light`, `matrix`, and `outrun`. Each `.qss` is complete and applied verbatim — there is no master template and no token substitution, so a theme is readable and editable on its own.

Canvas scene colours are not in the stylesheet, because a stylesheet cannot reach the vispy scene: they live in `{name}.scene.json` and are applied by `VolumeCanvas.apply_theme`.

The dark theme's chrome:

| Role | Where | Value |
|---|---|---|
| Ordinary text | `QWidget { color }` | `#cfe3ff` |
| Panel surface | `QWidget`/`QDialog`/`#popover` background | `rgba(21,27,37,242)` |
| Input fill | `QLineEdit, QPlainTextEdit { background }` | `#202a3b` |
| Resting control border | those blocks' `border` | `#5f7799` |
| Focused border | `:focus` | `#8fb4e8`, **2 px** |

The actual values for other themes come from their own `.qss` files, not from copies of the dark-theme values. The four are structurally identical and differ only in colour.

A broad selector such as `QFrame { background: ... }` also matches frame subclasses nested inside a panel, including input fields and scroll areas. This can make a field indistinguishable from its panel. Scope fills to named surfaces such as `#actionBar`, `#popover`, `#ruleBar`, `#inspector`, and `#viewSnaps`; keep grouping frames such as `#barTools` and `#barCluster` visually transparent where required.

A type selector matches the widget type exactly enough to exclude its base class: `QFrame#barDivider` styles a `QFrame` and leaves a plain `QWidget` unstyled. Build the type the selector names.

A widget-local `setStyleSheet` overrides the application sheet, so a rule duplicated there silently wins over the theme. The help dialog was the standing example — it re-declared `QDialog`, `QPushButton` and `QScrollBar` with different values, and rendered its buttons in the panel colour instead of the theme's field colour. `app.setStyleSheet` already cascades to top-level windows, so the local sheet was removed and the theme governs.

QSS lengths are content-box: Qt adds the border, so `min-height: 22px` on a `QPushButton` renders 30 px. Fixed sizes therefore stay in Python as `setFixed*` calls; only genuinely per-instance values (a series swatch's colour) belong in a widget-local sheet.

## 3. Popover coordinates and layout

Qt coordinate APIs use different spaces:

- `mapFromGlobal(p)` returns a point in the receiving widget's local coordinates.
- `geometry()` describes the widget's rectangle in its parent's coordinates.
- `rect()` describes the widget's own extent in local coordinates.

The old click-away failure came from comparing `geometry()` against `mapFromGlobal(p)`. A popover located far from its parent's origin could then report every interior click as outside, closing as soon as the user tried to interact with it.

For containment in local coordinates, compare the mapped point against `rect()`. Keep the trigger-button test consistent with this rule.

The rule bar is attached to the bottom of the window. Its popovers must therefore open upward, with their bottom edge `POPOVER_GAP` above the trigger's top edge, and remain within the cell.

Do not add an overlay as a new layout row merely to position it. Resizing the canvas changes the camera view; the Free-Fly hint and inspector are overlays in transparent hosts so they can be lifted without resizing the scene.

The inspector occupies the lower-right area above the count box. The hint occupies the lower-left area above the rule bar. Both must remain mouse-transparent.

## 4. Mouse schema and Vispy event delivery

`MOUSE_SCHEMA` is the source for orbit-mode gestures. `MOUSE_SCHEMA_BY_BUTTON`, `_schema_action`, `MOUSE_SCHEMA_SUMMARY`, the navigation tooltip, and `--uitest` must remain consistent with it.

Do not confuse Qt and Vispy button IDs. Vispy uses `1` for left, `2` for right, and `3` for the wheel button. The wheel-scroll event is separate and uses no pressed button (`0` in the schema). Qt numbers the wheel button differently.

The turntable must not handle its own mouse gestures. Vispy's turntable has a right-drag zoom binding, which conflicts with the engine's right-drag pan. Handling the same event later does not reliably undo the camera's earlier action: event-handled state can be rewritten during scene delivery. Keep `turntable.interactive = False` in Regular mode.

The engine handles gestures through `canvas.events`, not the viewbox. Vispy can forward viewbox events only when a visual is found under the pointer; that makes interaction unreliable in gaps between points. Connect the schema at the canvas and use `position="first"` so the schema's handler runs before hover inspection.

The orbit schema and Free-Fly controls are mutually exclusive. In Free-Fly, the camera remains interactive; mouse drag turns the head, the wheel dollies, WASD moves, arrows strafe, and Space/Shift ascend or descend.

### Drag invariants

A drag must be computed from its press-time state and current pointer position. Accumulating a translation or rotation on every move event makes the result depend on event frequency and prevents exact return to the starting point.

Keep drag and keyboard pan paths conceptually distinct:

- `_pan_to` handles a drag's total displacement from its anchor.
- `_pan_screen` handles one incremental keyboard displacement.

The first pressed button owns the active gesture. A second button must not steal it, and a move with no relevant button held must not continue it. If a release is lost (for example, when focus changes), the next press must discard the stale gesture and re-anchor.

Stepped wheel zoom and continuous wheel-button zoom are intentionally different:

- Wheel scroll applies a fixed `ZOOM_NOTCH` factor per notch.
- Wheel-button drag applies continuous zoom using `exp(ZOOM_DRAG_PER_PX * pixels)`.

Do not unify these into one speed constant or quantize the drag into steps. Both paths must clamp at `ZOOM_SCALE_MIN` and `ZOOM_SCALE_MAX`.

`Shift` + left-drag overrides the ordinary left-drag rotation with pan. `MOUSE_PAN_ALIASES` documents the override. Match the Shift modifier in a way that accepts real Vispy key objects as well as supported string representations.

Back and forward mouse buttons remain unbound. Do not add a catch-all fallback for undeclared buttons.

## 5. Keyboard events and view modes

The canvas must be created with `keys=None`, not `keys="interactive"`. Vispy's interactive preset binds F11 to fullscreen and Escape to closing the canvas, and its handler does not reliably defer to `event.handled`. These defaults conflict with the engine's mode switching and Escape behavior.

F11 calls `self.mode_toggle.click()`. This ensures that keyboard activation follows the same signal path as a mouse click and cannot drift into a separate mode-transition implementation.

Escape escalates: exit Free-Fly first, otherwise dismiss an open popover, otherwise close the window.

The Qt backend translates printable keys using the Qt key code. Its mapping does not contain letter keys, so a key such as `a` can arrive as `Key('A')`. Normalize single-character names in the engine's `_on_key` handler. Tests must deliver keys through the same translation logic as real events; hand-constructing a lower-case key can make a broken handler appear correct.

WASD and arrow keys are aliases in Regular mode and must have equal movement vectors. Opposing directions must be exact negatives. The documented directions are in the camera-travelling sense: `Right` is `+x`, `Up` is `-y`, and `Left` moves `center` in `-X`. Do not infer direction from how the volume appears to slide on screen.

Both modes use `+z` as up. `FLY_UP` must agree with the Regular turntable's world-up axis. The Free-Fly camera's `up`, `_quat_from_forward` horizon reference, and `_move_basis` must use the same convention.

`FLY_EAST` defines the yaw-zero direction and must be perpendicular to `FLY_UP`. Its choice fixes the origin of yaw; the angles are re-anchored on each mouse press.

### Free-Fly look

Free-Fly look is a screen-space interaction, not a scene-space one.

- Read raw pixel coordinates from `event.mouse_event.pos`, not `SceneMouseEvent.pos`.
- Apply `LOOK_DEG_PER_PX` to pixel travel. The same total travel must produce the same angle whether it arrives in one event or several.
- Re-anchor the angles on every press so a mode switch, view snap, or camera-key movement cannot cause the next drag to snap back.
- Use `_calibrate_look` to determine the signs that move the forward direction toward the camera's own screen-right and screen-up. Screen Y increases downward, so pitch requires the corresponding sign adjustment.
- Clamp pitch to `MAX_ELEVATION_DEG`. Clamp the angle itself, not an overshot camera orientation after the fact.
- Use `_quat_from_forward` for the forward-to-quaternion conversion. It rows the axes and corrects `r` when the determinant is negative. Do not replace it with a superficially similar axes-to-quaternion helper without proving the conventions are equivalent.

The view toggle label, camera, check state, and Free-Fly hint must change together. The canvas's `is_fly` is authoritative; `_sync_mode_label` must reflect the live mode.

## 6. Filtering, highlighting, and inspector state

Focus/Context changes the visual treatment of selected points, not which points are selected. The rule field and engine filtering/highlighting logic determine the selected set.

- Focus: draw the filtered set normally and highlighted points near-white.
- Context: fade the filtered set except for highlighted points, which remain prominent.
- The faint layer is `focus & ~highlight`. It is never `~focus`; excluded points must not reappear as context.
- Draw marked points through `marked_layer` alone so the channel color cannot show through them.

The rule parser must preserve the last accepted state. `refresh()` is the path that commits `engine.rule_text`. A rejected candidate must not replace the last good rule.

`_split_preview` saves and restores `rule_text` when previewing a candidate. Do not assign an unvalidated candidate to the engine and then attempt to restore only the focus mask: a later `focus_mask()` can return `None`, blanking the view after a typo.

The inspector describes the point, not the projection. Its payload must be built once and remain consistent across view modes. Keep factors exactly once, as `fibre F(n)`.

The count box reports carrier, filtered, and highlighted counts; highlighted is always a subset of filtered. A color-map change should repaint the existing data, not refilter it or mutate the query or epoch.

## 7. Controls deliberately removed

These controls were removed intentionally and should not be reintroduced as unused widgets:

| Removed control | Reason | Replacement / current behavior |
|---|---|---|
| `√K` toggle | A monotonic transform did not resolve the existing rank collisions and compressed Omega layers. | `axis_column("K")` is the raw statistic shared by window and canvas; the `K` / `K_raw` split is gone. |
| `Pan` toggle | Duplicated gesture routing after the mouse schema was introduced. | Right-drag and `Shift` + left-drag pan. |
| Navigation `Reset` | Re-fitting is already performed by every view snap, so a separate reset action duplicated behavior. | The four snap buttons, including `Default`, re-fit the view. |
| `M₃` column and inspector line | The quantity was not an axis used by any view; displaying it suggested it mattered when it did not. | `MOMENT_ORDERS = 2`. |

Absence is intentional. Do not preserve these controls as disabled UI or add them back under a different label without an explicit product decision.

## 8. UI testing: guarantees and limits

`--uitest` exercises real Vispy events through `canvas.events` instead of calling handlers directly. This verifies the event objects and their wiring as well as the resulting state.

Tests should prove meaningful outcomes, not merely that something changed. Important assertions include:

- Visible widgets resolve to the engine font and size, including scene labels, combo popups, help headings, and hosted popover widgets.
- Popovers do not leak platform-default light surfaces; actual rendered pixels and input fills are checked.
- Hit tests accept the centers of visible controls.
- Popovers open above their triggers, and the help button remains at the action bar's right end.
- Macro menu contents match the store, and edit/remove operations update the correct state and file.
- Mouse gestures change only their declared camera properties; their results are independent of event count and can return exactly to their press-time state.
- Unbound buttons do nothing, and Free-Fly disables and restores the orbit schema correctly.
- Keyboard aliases, opposing directions, view-snap angles, look direction/rate/clamp, mode transitions, and hint placement remain coherent.
- Screenshot layout, tile cameras, gutter, file encoding, handler routing, and cancellation behavior are correct.

A test must assert that it sampled something. Popover checks should verify that the expected popovers opened and the expected controls or pixels were inspected. A check that accidentally samples zero widgets or an empty image must fail rather than pass.

Tests must not leak layout mutations into subsequent assertions. In particular, do not scroll popovers during a check unless the scroll state is restored. If a control is below the visible fold, record that it was not covered instead of claiming the whole popover was tested.

### Behaviors not proven by the headless UI test

Do not claim that `--uitest` verifies all visual behavior. The offscreen environment has real limits:

- Window-manager behavior such as whether F11 changes fullscreen or Escape closes the window cannot be reliably observed. The canvas binding list is checked instead.
- The exact human-perceived direction of pan keys and the pitch direction of Free-Fly look are documented contracts; headless checks verify their mathematical coherence, not what a person sees on a display.
- Closing the window and ending the run is not fully asserted.
- `SceneCanvas.render` requires a GL context unavailable to the offscreen platform. Tests can verify screenshot camera selection, layout, output writing, button wiring, and cancellation, but not that the rendered scene pixels are correct.

If one of these behaviors changes, use an appropriate real-display/manual verification rather than weakening the headless suite or claiming an unperformed check passed.

## 9. Maintaining these notes

Update this document when an implementation detail or test limitation changes. Keep explanations here only when they prevent a plausible regression or explain a non-obvious constraint.

Keep `UI_RULES.md` short and prescriptive. Do not copy these explanations into it. When a reference note becomes a direct behavioral requirement, add a concise rule to `UI_RULES.md` and keep the detailed explanation here.
