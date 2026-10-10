# Engine UI rules

Scope: everything under `engine/` — `app/ui/window.py`, `main.py`, `app/ui/canvas.py`, the
popovers, the action bar, the inspector, the rule field. Not the notebooks, not the
figures. There is no other UI in this project, so the engine is the whole interface.

The file is in three parts, and the split is by lifetime rather than by topic. **The
contract** is what the code must do and changes when the code changes. **Checked by**
maps each rule to the check that holds it. **Rationale** is the evidence — the
measurement, the mutation, the bug a rule came out of — and is kept verbatim so
nobody re-litigates a decision that was already settled by measurement. A decision and
its rationale are never stated twice.

---

# The contract

## 1. One font, one size, and it is the inspector's

- One family and one size for the entire engine UI, declared once as `UI_FONT_FAMILY`
  and `UI_FONT_PT` in `engine/app/ui/window.py`, set by the inspector. Nothing gets a
  different typeface, and nothing gets a proportional face "just for a heading".
- The family is the generic name `monospace`, never a concrete family.
- The size is 8pt everywhere, including the bar.
- The font reaches every widget by three routes, and all three are needed:
  `apply_ui_font()` (called from both entry points in `main.py`) sets the application
  font; `UI_QSS`, set on the window so it cascades to every child, names the family
  **and** the size in each of its rules; `apply_ui_font()` also sets
  `StyleHint.Monospace` and `setFixedPitch(True)`.
- **When adding a stylesheet, name the family and the size in it.**
- A fixed pixel width comes from `QFontMetrics(widget.font()).horizontalAdvance(label)`,
  never from a number typed into `setFixedWidth`. **If a label can grow, derive the
  width.**

## 2. One palette per theme, dark by default

- Every colour is a token in a JSON theme under `config/themes/`, read by
  `app/ui/theme.py`. There are no colour literals in the chrome, and the panel
  background is a single value per theme, used by every frame, popover, bar and
  overlay.
- A theme is validated as it loads — structurally, and against the WCAG 2.1
  contrast floors in `theme.py`; a theme that cannot be read fails at launch.
  Four ship: `dark` (default), `light`, and `cb-dark`/`cb-light` for
  colour-vision deficiencies.
- Text is always a light tint of the panel. The default `dark` theme:

| token | hex | on `UI_PANEL_BG` | used for |
|---|---|---|---|
| `UI_TEXT_STRONG` | `#e8eef7` | 14.8:1 | headline, the inspector's own text |
| `UI_TEXT` | `#cfe3ff` | 13.2:1 | ordinary text |
| `UI_TEXT_DIM` | `#8fa3bf` | 6.7:1 | secondary text, still fully legible |
| `UI_ACCENT` | `#7fb0ff` | 7.9:1 | focus ring, checked indicator |

- `UI_TEXT_DISABLED` is exempt from the text contrast rules but is still chosen to be
  visible.
- Panel fills are scoped by object name — `#actionBar`, `#popover`, `#ruleBar`,
  `#inspector`, `#viewSnaps`, and the grouping frames that must stay invisible
  (`#barTools`, `#barCluster`). **Never a blanket `QFrame` background rule.**

## 3. An interactive field must look interactive

Anything you can click, type into or scroll gets a lighter border and a fill one step
lighter than the panel.

| token | value | at rest / on focus |
|---|---|---|
| `UI_BORDER_INPUT` | `#5f7799` | 1px at rest, 3.15:1 against the field |
| `UI_BORDER_FOCUS` | `#8fb4e8` | 2px on focus, 8.1:1 against the panel |
| `UI_FIELD_BG` | `#202a3b` | the fill |

- **The border is the point, not the fill.** A checkbox indicator and a spin box are
  only about twelve pixels across, so at that size the fill is nearly invisible and the
  boundary is what tells you the thing is a control.
- A field's fill is never the panel's fill. If they match, it is a label.
- Focus is a change in the border — colour **and** weight — not a colour shift alone.
- Checkbox and radio indicators get the same border as a text field, with the checked
  state filled in `UI_ACCENT`.
- Scrollbars are styled too.
- Disabled controls keep a visible border and use `UI_TEXT_DISABLED`; they do not
  disappear into the panel.

## 4. A popover must not eat clicks on its own controls

**Never compare `geometry()` against a point from `mapFromGlobal`.** They are in
different coordinate spaces. Use `rect()`.

| call | returns |
|---|---|
| `mapFromGlobal(p)` | a point in the widget's **own** coordinates, top-left `(0, 0)` |
| `geometry()` | the widget's rect in the **parent's** coordinates, top-left is its position within the parent |
| `rect()` | the widget's own extent, in the space `mapFromGlobal` returns |

This applies to any containment test in the engine, including the trigger button's own
test in the click-away handler. `QRect.contains` excludes the right and bottom edges,
which is fine for a click test.

## 5. One mouse schema, and it is declared

Written once as `MOUSE_SCHEMA` in `app/ui/window.py`:

| input | action | what it moves |
|---|---|---|
| left-button + move | **rotate** the coordinate system / volume | `azimuth`, `elevation` |
| wheel, one notch per click | **zoom in / out**, stepped | `scale_factor` |
| wheel button + move | **fractionless zoom in / out** | `scale_factor` |
| right-button + move | **pan** | `center` |

- The table **is** the dispatch: `_schema_action` reads `MOUSE_SCHEMA_BY_BUTTON`, the nav
  cluster's tooltip is generated from it (`MOUSE_SCHEMA_SUMMARY`), and `--uitest` takes its
  button ids from it. There is no second place where a gesture is decided, and no help text
  that is not the table.
- `button` is *vispy's* mouse id, not Qt's: **1 left, 2 right, 3 the wheel button**. Qt
  numbers the wheel button 4. The wheel *scroll* carries no button at all, so its row is
  0 — and the wheel row and the wheel-button row are both present rather than one
  replacing the other, because stepped and continuous zoom are different gestures.
- **"Fractionless" means a rate, not a step.** The wheel is stepped: a fixed factor
  `ZOOM_NOTCH` per click, repeatable by count and undone by counting back. The
  wheel-button drag is continuous: `exp(ZOOM_DRAG_PER_PX * pixels)`, proportional at
  every scale. Two constants, not one — a notch and a rate are different quantities.
- **A drag is anchored at its press, never at its last event.** The press records the
  camera state (angles, scale, centre, press position) and every move recomputes from
  *that*. The scale factor and the centre both round-trip exactly.
- Only one gesture is live at a time. The first button down owns it; a move whose button
  is no longer held ends the gesture.
- A press drops a gesture whose button is not in the press's own `buttons`, and starts
  its own — so a drag survives a release it never receives.
- **The camera answers no mouse of its own.** `VolumeCanvas.__init__` sets
  `turntable.interactive = False`. The keyboard is unaffected: `BaseCamera.viewbox_key_event`
  is not gated on `interactive`, so Backspace still resets the view.
- The schema is connected at the canvas, not at the viewbox — `canvas.events`, which the
  backend emits unconditionally. `position="first"` on every one of those connections is
  what keeps a drag from also driving the hover inspector.
- The zoom is bounded by `ZOOM_SCALE_MIN` / `ZOOM_SCALE_MAX` on both paths, reached by
  holding still at the end of a sweep and never by overshooting and snapping back.
- `Shift`+left-drag pans instead of rotating. It is not a row, because it adds no button:
  it re-points the left button the table already gives to rotation. `MOUSE_PAN_ALIASES`
  names it, the tooltip prints it, and the test drags with it — asserting both halves,
  since the alias is only meaningful against what it overrides. `Shift` is compared as
  `keys.SHIFT`, not the string `"shift"`, so a real vispy `Key` and a plain string
  modifier both match.
- The back and forward buttons (vispy ids 4 and 5) are unbound and asserted unbound.
  There is no fallback gesture and no "anything that is not a rotate pans".
- **Free fly is exempt, and says so.** Free fly is not orbiting a volume: it flies
  (`WASD`, Space, `Shift`), mouse-drag turns the head, and the wheel dollies forward. Its
  camera stays interactive, the orbit schema is inert while fly is on, and the nav
  tooltip says which control set is live.

### The pan keys move the camera, not the content

`Left`/`Right`/`Up`/`Down` and their `a`/`d`/`w`/`s` aliases drive
`VolumeWindow._pan_screen`, whose `ds` is a screen displacement in *pixel* convention.
The table reads in the camera-travelling sense: **`Right` is `+x` and `Up` is `-y`**, and
`Left` moves `center` in `-X`.

## 6. Two view modes, and the engine owns both its keys

| | Regular | Free-Fly |
|---|---|---|
| camera | turntable, orthographic | first person, `fov=50` |
| up axis | `+z` (vispy's default) | `+z` (`FLY_UP`) — the same one |
| mouse | the schema of §5 | hold left to look; wheel dollies |
| `WASD` | pans the volume | flies |
| arrows | pan (with WASD) | strafe |
| `Space` / `Shift` | nothing | ascend / descend |
| way out | `F11` or the bar's toggle | `F11`, `ESC`, or the bar's toggle |

- `F11` and the bar's toggle are the same action **by construction**: the key handler
  calls `self.mode_toggle.click()`, so it goes through the button's `toggled` signal into
  `_apply_view_mode`, which is also where a click arrives. There is no second path.
- **The canvas is built with `keys=None`**, not vispy's `keys="interactive"`. That preset
  binds F11 to fullscreen and Escape to close the canvas, and its handler does not
  consult `event.handled`. `VolumeWindow._on_key` therefore owns all four keys.
- `Escape` escalates rather than being one behaviour: leave free-fly, else close a
  popover, else close the window.
- **Regular mode pans with WASD *and* the arrows** — two names for one table.
- **The case belongs to the engine, not the table.** vispy's Qt backend translates a
  printable key with `chr(<Qt key code>)` and its `KEYMAP` holds no letters at all, so
  pressing `a` arrives as `Key('A')`. `_on_key` lower-cases a single-character key name.
- Opposed keys are exact negatives, and each arrow is asserted equal to its letter — not
  merely "both move something".
- **Both modes agree on which way is up.** `FLY_UP` is `+z`, the Omega layer axis, which
  is what the turntable already rendered upwards. Four places read it: the camera's own
  `up`, `_quat_from_forward`'s level-horizon reference, `_move_basis`'s basis, and (via
  `self.up`) vispy's auto-roll, which is switched off anyway.
- `FLY_EAST` is any direction perpendicular to `FLY_UP` — the zero of yaw. Which direction
  it is only fixes where yaw reads zero, and the angles are re-anchored on every press, so
  it is not observable.
- **Free-fly look: pixels, incrementally, and clamped.** Holding the left button steers;
  the view follows the mouse one `LOOK_DEG_PER_PX` per pixel and stays where it is on
  release — a flight-sim mouse-stick, not a rubber band back to the point you pressed.

  | property | rule |
  |---|---|
  | delta | screen pixels — `event.mouse_event.pos`, never `SceneMouseEvent.pos` |
  | angles | re-anchored on every press, not carried between drags |
  | direction | measured, not remembered — `_calibrate_look` keeps the sign that moves the forward toward the camera's own screen-right (yaw) and screen-up (pitch); pitch then applied negated, because screen y grows downward |
  | pitch | clamped to `MAX_ELEVATION_DEG` |

- `_quat_from_forward` is the one forward-to-quaternion mapping, and the reason the look
  goes through it. It rows the axes and flips `r` when the determinant goes negative.
- **The mode toggle names the mode that is live.** The nav cluster is one checkable
  button reading `Regular` or `Free-Fly`, declared once as `VIEW_MODES` with the label
  *and* the tooltip per mode. `_sync_mode_label` reads the canvas's `is_fly`, not the
  button's check state, so the canvas is the single authority. Its width is measured
  across both labels from the font actually installed, like the view cluster's.
- **The display toggle is a highlighting mode: `Focus` or `Context`.** What is
  *selected* comes from the rule field, by `filter()` and `highlight()`; the toggle
  chooses only how the marked points read. `Focus` draws the reduced set normally and
  the highlighted points near-white; `Context` fades the reduced set and lets them
  shine. The faint layer is `focus & ~highlight` — the reduced set minus the marked
  points — and **never `~focus`**: the excluded set is not drawn in either mode. It
  used to be the complement, which meant the faint layer *grew* as the filter narrowed,
  and is why the pair was renamed rather than re-labelled. A marked point is drawn by
  `marked_layer` alone, so a channel colour never shows through it.
- **A rejected rule leaves the engine holding the last good RULE, not just the last
  good focus.** `refresh()` is the only thing that sets `engine.rule_text`, and a
  rejected rule never reaches it. Asking the splitter about a candidate therefore has to
  go through a string — `_split_preview` saves and restores `rule_text` — because
  setting it first would replace the good rule along with the good focus, and the next
  `focus_mask()` would return `None`: the view would blank one repaint after a typo
  instead of holding steady.
- **The inspector shows the same thing in every view mode.** The payload is built once,
  with no branch, and the factors appear exactly once, as `fibre F(n)`.
- **The free-fly hint** is a small overlay, bottom-left, shown only while Free-Fly is
  live, reading `FLY_HINT_TEXT`. It rides above the rule bar in a transparent
  host, like the inspector, and is mouse-transparent.
- **The rule bar is centred and fixed-width.** The field is a fixed width, so typing never
  squeezes it; the status is the elastic end and shows only the generated half of the query
  (the named series layers). The typed rule is in the field already and is **not** echoed.
- **The counts are a corner box, not a line of text.** `carrier` / `filtered` /
  `highlighted`, in a framed box in the window's lower-right corner (`_build_focus_count`,
  `_update_focus_count`); highlighted is always a subset of filtered.
- **The bottom-corner overlays are lifted, not stacked.** The bar sits along the bottom
  edge, so the hint and the inspector ride in transparent hosts lifted clear of the bar
  (`_lift_above_bar`); the count box takes the corner and the inspector rides above it.
- **A control that cannot change anything does not belong in the bar.** See §7.
- **Name a control for the thing it acts on, in the frame the reader is looking at.** The
  camera cluster is one button per plane (`Top X/Y`, `Side Y/Z`, `Front X/Z`) plus
  `Default`, where the axis pair in the name is the pair the button puts on screen.
- **One source of truth per value.** `UI_FONT_FAMILY`, `UI_FONT_PT` and the colour tokens
  are imported rather than retyped. Follow this for anything else that appears in more
  than one stylesheet.
- **Stylesheets are additive and scoped.** An overlay appends only the rule it needs
  (`OVERLAY_FRAME_QSS + OVERLAY_BUTTON_QSS`) rather than restating a whole panel.
- **When adding a widget type,** give it a rule in `UI_QSS`. A type with no rule inherits
  the platform's light theme.

## 7. Removed controls

Asserted as *absent*, not merely unused — re-adding any of these fails a check, because
a dead control is a promise with nothing behind it and "no longer connected" is invisible
from the outside.

| control | why it was dead | what replaced it |
|---|---|---|
| `√K` toggle | A two-radio cluster re-expressing Y as `sqrt(K)`. `sqrt` is strictly increasing, so it preserved the rank order of every point and mapped all 99 colliding K values to the same 99 colliding points: it could not reveal structure that was not already visible. What it did do was compress the Omega layers the engine stratifies on, by 17–49% for every Omega ≥ 4 | Nothing. `axis_column("K")` is now the raw statistic that `window` and `canvas` both read, and the `K`/`K_raw` split it forced is gone |
| `Pan` toggle | It *could* change something, but only something already changed elsewhere: once the mouse schema landed, right-drag panned and `Shift`+left-drag panned, so all the toggle did was re-point the left button at a gesture the schema had already routed — a second place to change one decision, able to contradict the table without the table knowing | §5: right-drag and `Shift`+left-drag |
| nav `Reset` | The only button that re-fitted *and* kept the current angle, a difference nobody asks for by name. `_on_cube_view` calls `reset_view()` for *every* snap, so any of the four is a way out of a zoom the wheel has made unusable | `Default` covers the remaining case |
| `M₃` column and its inspector line | Never an axis of any view, so the "retained" line was a moment nothing read, displayed under a label explaining that nothing read it. Carrying a quantity the view does not use costs work on every hover and invites a reader to believe it matters | `MOMENT_ORDERS = 2` |

## 8. The rule bar's menus open upward, and the help sits above them

- The rule bar is on the bottom edge, so every panel it opens goes **up**: the popover's
  bottom edge is `POPOVER_GAP` above its trigger's top edge. A panel that dropped below
  the bar would leave the window.
- The bar carries five triggers in reading order — `Macros`, `Carrier`, `Datasets`,
  `Series`, `Screenshot` — each inserted immediately before the export button, so the export
  stays at the bar's right end however many are added.
- The three data pickers are one question each: which carrier, which of my own columns,
  which series. They are separate panels because a dataset file in a carrier row would be
  loaded as a carrier and fail on a missing K.
- **The macros menu is a picture of the store, rebuilt per open.** An engine macro is
  listed dimmed and carries no edit and no remove, because the engine refuses both; a
  custom one carries both.
- **The screenshot tool writes what is on screen.** The current view, or the current view
  plus the three declared planes tiled into one PNG with a gutter of the view background.
  The render goes through the canvas's own camera, so the file is the view rather than a
  second description of it.
- The help is a `?` at the action bar's right end, just below it, not on the rule bar: the
  bar is the thing being explained.

---

# Checked by

`--uitest` pushes real vispy events through `canvas.events` (not straight into a handler,
so the wiring and the event objects are exercised too). Every row has been
mutation-tested by breaking the thing it guards and confirming the failure.

## Font, palette, fields, popovers

| check | what it pins | mutation caught |
|---|---|---|
| "every visible widget is at the one font size" | walks every visible widget in the window and compares `font().pointSize()` to `UI_FONT_PT` | a role reverting to a second size |
| "every chrome widget resolves to the one engine font" | samples the bar buttons, the mode and display radios, the rule field, the rule status and the inspector, and compares the family Qt *actually resolved* (`QFontInfo`), not the one requested | naming a concrete family |
| "every popover's hosted widgets use the same font" | opens all five popovers and samples every visible descendant | a popover host with no rule |
| "no panel renders a light block, and every control shows its field fill" | grabs all five popovers and counts actual pixels; a *near-white, unsaturated* area of any size fails, which is the signature of the platform's light theme leaking in. The field fill and the input border are demanded only of a popover that hosts an input — the macros menu and the screenshot tool are labels and buttons, and a colour they never paint is not a colour they lost | dropping the panel tokens; demanding a field fill from a popover with no field |
| "an input field's fill is the field fill, not the panel's" | samples the fields while their popovers are open and compares the rendered interior against the panel token | removing the field fill |
| "every on-screen control inside a popover is inside its hit test" | asserts `contains_global` accepts the centre of every visible text field, spin box, text area and checkbox | the `geometry()`-against-`mapFromGlobal` fault of §4 |
| "every panel opens above its trigger, one gap clear of the bar" | the rule bar is on the bottom edge, so each panel's bottom edge is `POPOVER_GAP` above its trigger's top edge, and the panel stays inside the cell | anchoring below the trigger, which puts the panel off the window |
| "the help is a button at the bar's right end, below it" | the "?" is a real button in the canvas cell, under the action bar and at its right end, carrying the key in its tooltip | a help that is a hidden shortcut, or one welded to the rule bar |
| "the macros menu lists exactly what the engine holds" | the rows are rebuilt per open and compared against `macro_names()`; an engine macro carries no edit and no remove, a custom one both | a stale list, or offering remove on a macro the engine refuses to remove |
| "editing a custom macro loads its name and its body into the bar" | the edit button fills the name field and the rule field and closes the panel | an edit that only closes the panel |
| "removing a custom macro reaches the engine, the menu and the file" | the ✕ drops the name from the registry, from the rebuilt rows and from the store file | a removal that leaves the file behind |
| "every declared view is exactly the camera it names" | each `VIEW_CUBE` angle is compared against the camera `view_camera` builds for it, with `fov 0.0` and `up "+z"` | a half-degree off, which is a picture of the wrong thing |
| "four panels tile to one image with a one-pixel gutter" | the composed image is `(2h+1, 2w+1, 4)`, the gutter is the view background, and each tile's centre is its own panel's colour in reading order: current, Top X/Y, Side Y/Z, Front X/Z | a panel dropped, stretched or averaged into place |
| "a screenshot is written as a readable PNG of its own size" | the file is read back and its pixels compared with the array that was written | a file that is not a PNG, or one that loses a channel |
| "each button asks for its own file, in the order it is offered" | the two screenshot buttons are clicked and the mode each passes to the handler is recorded | a button wired to the wrong mode |
| "a cancelled save writes nothing and asks for its own file name" | the dialog is cancelled and the handler returns 0 without rendering, having asked for `scene.png` or `scene_all_views.png` | a cancelled save that renders anyway |

## Mouse schema and view modes

| check | what it pins | mutation caught |
|---|---|---|
| the orbit camera is non-interactive | `turntable.interactive` is false | re-enabling the camera's own bindings |
| left-drag moves the angles by the declared rate **and nothing else** | azimuth/elevation only | a left-drag that also pans or zooms |
| the wheel moves the scale by a whole number of notches, reverses by counting them back, and touches no other property | stepped zoom is countable | quantising the drag zoom into notches |
| a wheel-button drag is continuous, depends on distance rather than on the number of move events, and returns to the press scale exactly | the drag is a rate, not a per-event step | un-anchoring the drag |
| right-drag moves the centre **and nothing else**, travels the same distance whether the drag arrives in one move event or four, returns to the press centre exactly, and uses both screen axes | a pan that also orbited would pass a "did something move" test | giving the right button to zoom; flattening the pan to one axis |
| `Shift`+left-drag pans while plain left-drag rotates | both halves, since the alias is only meaningful against what it overrides | making `Shift`+left-drag rotate |
| with two buttons down the first one keeps the drag; a move with nothing held moves nothing; a press with no release in between re-anchors | one gesture at a time, and it survives a lost release | letting a second press steal the gesture; letting a buttonless move keep one |
| an unnamed button moves nothing | back and forward are unbound | a fallback binding |
| a long sweep stops at both declared bounds | the zoom clamp | removing the clamp |
| every declared gesture is named in the help, no two buttons share an action, and every declared action is one the dispatch implements | the table is the whole contract | a row added without a dispatch |
| the schema is inert in free fly and live again after it | the exemption, in both directions | a free-fly path that leaves the schema live |
| the pan keys: every pan key moves the camera, each WASD alias equals its arrow, opposed keys are exact negatives, and `Up` must differ from `Left` | the table's *coherence*, not its direction | re-adding the arrow aliases; giving an arrow a flipped sign |
| every pan key moves the camera, each arrow equals its letter, and the platform's upper-case letter key still pans | `_qt_key` delivers what Qt really delivers | making the check fake a lower-case key; removing the case normalisation (all four letters die) |
| clicking all four snap buttons from a deliberately halved scale factor lands on the same re-fitted value | the cluster is a way out of a zoom the wheel made unusable | making only `Default` re-fit the zoom |
| the view cluster sits at its declared `(azimuth, elevation, roll)` | the labels promise an axis pair, so each button is compared against the table | a name drifting from the camera it drives |
| a 0-pixel move with the button held turns the view by **nothing**; 40 pixels turns it by exactly `LOOK_DEG_PER_PX * 40`, identically as 1, 4 or 8 move events | the look is a rate in screen pixels | re-differencing scene-space `pos`; anchoring the delta at the press |
| the look turns **the way the drag reads**, resolved in the screen frame | dragging right moves the forward toward the camera's own screen-right. A total of N degrees reads the same whether the view turned left or right, so the magnitude checks cannot see an inverted look at all — this is the check that can | inverting the yaw sign; inverting the pitch sign |
| unbounded pitch travel parks the view exactly **on** `MAX_ELEVATION_DEG`, read along `FLY_UP` | not merely inside a bound: 1000 degrees wraps anywhere | removing the pitch clamp; removing the re-anchor |
| free-fly's up axis is the axis Regular mode renders up | asserted as *the same axis* rather than a hard-coded vector | putting the fly camera's up back to `+y` |
| the hint is hidden in Regular, shown in Free-Fly, carries `FLY_HINT_TEXT`, is mouse-transparent, and overlaps neither the rule bar nor the inspector | the escape route is on screen | never showing the hint |
| `F11` enters and `ESC` leaves, switching camera, label, check state and hint together, through a **real** key event on the canvas | the engine owns both keys | restoring `keys="interactive"`; disabling the F11 branch |
| each mode's help names the keys that work *in that mode* — `F11` in both, `ESC` in Free-Fly only | the help is not a transcript of the schema | dropping the arrows again |
| the canvas carries **no vispy key bindings** (`_keys_check` empty) | the only headless-observable form of "F11 does not go fullscreen" | restoring `keys="interactive"` |
| the base colour scheme is a rainbow, one colour per chosen count; the count switch repaints and the two counts really differ; a colour change leaves the filter, the query and the epoch alone | turbo, and that recolouring is not a refilter | swapping the colour table |
| the inspector clears the rule bar and floats bottom-right above the count box; every focused point is drawn once, with an RGBA face colour | the lift, asserted as a pair because either half alone is vacuous | dropping the lift host |
| the pan keys' `Up` differs from `Left`, and the calibration leaves no fraction of a degree on a bare click | `_calibrate_look` is restored | leaving the calibration un-restored |

## Not asserted

Recorded rather than implied, because a check that cannot see the failure mode is not a
check:

- **Which flag the mode toggle's label is read from.** `_sync_mode_label` reads the
  canvas's `is_fly`, not the button's check state. The two cannot diverge today, because
  `_on_fly_mode` is the only writer of the mode — so swapping them passes. This is a
  statement about which flag is the source, not about behaviour.
- **That `F11` does not toggle fullscreen, and that `ESC` does not close the window.**
  Both are window-manager behaviours the offscreen platform silently ignores, so only the
  binding list is checked.
- **The pitch *direction* (drag up pitches up).** Not assertable headlessly; it is
  specified in the contract instead.
- **The direction the pan keys move the camera.** A test cannot assert that `Left` matches
  what a person sees on screen. The coherence is asserted; the direction is documented.
- **That closing the window ends the run**, which is why `Escape`'s last step is untested.
- **That a screenshot renders the scene.** `SceneCanvas.render` needs a GL context the
  offscreen platform cannot give it, so the tool is asserted around the render — the
  camera each panel comes from, the tiling, the file, the buttons reaching the handler —
  and never through it. On a real display the same code path runs; headlessly it cannot
  be made to run, and a check that calls it would be a check that fails on the environment.

---

# Rationale

Kept because it is the reason the rule is the rule. Each item below is the evidence for
a decision above, not a second statement of it.

## Why monospace, and why the generic name

Almost everything this UI prints is a number, a prime, an exponent, a log or a
coordinate. In a proportional face those do not line up, so a row of them cannot be read
as a row. Monospace also means a value in the inspector and the same value in a popover
occupy identical width, which is what makes the two comparable at a glance.

`monospace` resolves to whatever fixed-pitch face the platform provides, so the engine
inherits a font that is guaranteed to exist and guaranteed to be monospaced. Naming a
concrete family would look tidier and break the moment that font is missing, and it would
also leave the inspector on a different face from the rest of the panel, since the
inspector's rule resolves the generic name.

Size used to vary by role — 7pt in the bar, 8pt in the rule field and the inspector — and
that read as an inconsistency rather than as a hierarchy, because the bar holds no long
text and nothing there needed to be smaller. There is no long-text or dense-table
exception in this UI, so the exception was not earning anything.

### Why the family is named in every stylesheet rule

Qt merges stylesheet font properties over the widget's font, and that merge is partial: a
rule setting only `font-size` happens to keep the inherited family in the current Qt, but
relying on that is depending on an implementation detail rather than on a stated rule.
Naming the family in the rule makes each widget self-describing.

### Why a hard-coded width is a font assumption in disguise

The view cluster is the worked example: its four buttons are uniform width, sized to the
longest label ("Front X/Z", 59px) plus padding, giving 73px. When the labels were the
older short ones ("Top", "Left") a hard-coded 38px was enough; the moment the labels grew,
the hard-coded width would have clipped them, and the clipping would have looked like a
font problem rather than a sizing one. A hard-coded width is valid for exactly one
`UI_FONT_PT` and exactly one label, so it silently contradicts the "one size" rule.

## Why one palette

The palettes were previously three near-identical darks — `rgba(20,26,36,190)` for the
overlays, `rgba(20,26,36,205)` for the rule bar, `rgba(16,21,30,238)` for the popovers.
That is the worst case: too similar to read as a family, different enough to look like an
accident. They are now one `UI_PANEL_BG`.

This is a dark UI. The platform default is black text on a near-white window, which is
unreadable here, and that is exactly what several widgets were actually doing before these
tokens existed. The panel is translucent, so the worst case is not the canvas behind it
but a bright point passing behind: at the shipped alpha the dimmest text still measures
5.9:1 against pure white, so no geometry can wash it out.

### Why panel fills are scoped by object name

A rule of the form `QFrame { background: ... }` also matches every `QFrame` *inside* the
panel, and `QPlainTextEdit` and `QScrollArea` are `QFrame` subclasses. That put the panel
fill on top of the text fields, so a field rendered exactly the same colour as the panel it
sat on and stopped reading as a field at all.

## Why the border, not the fill

A checkbox indicator and a spin box are only about twelve pixels across, so at that size
the fill is nearly invisible and the boundary is what tells you the thing is a control.
The resting border measures 3.15:1 against the field and the focus border 8.1:1 against
the panel, both above the 3:1 that WCAG asks of a UI boundary.

Focus is a change in the border — colour *and* weight — so it is visible without relying on
colour vision. The tick on a checkbox is the accent on a dark well, not a platform glyph.
A default light scrollbar is a bright bar down the middle of a popover, which is the same
defect as a light text field.

## Why the hit test, and how it failed

A popover dismisses when you click outside it, so it has to answer "is this point inside
me?" correctly. Getting that wrong does not look like a styling fault: the panel opens, and
then the first click on any control inside it makes it vanish, which reads as "the control
is broken" rather than as a hit-test fault. That is exactly how it presented — Layers,
Omega-Filter and every other popover with an input appeared unusable.

Testing `geometry().contains(mapFromGlobal(p))` compares an offset against a position. The
popover sits several hundred pixels right of the parent's origin, so every point inside it
came back outside, and the click-away handler closed the panel on the first press.

## Two notes on how the checks were built

**Assert that you sampled something.** The field check and the popover font check were both
vacuous at first. The field check sampled only widgets in *closed* popovers, which grab as
empty, so it inspected nothing and passed; the font check passed because it had found no
popover to open. Both now assert a count (`sampled=`, `popovers=5`) and both fail loudly
when the field fill is removed, reporting `#ffffff` and `#efefef`, the original defect.

**Do not mutate layout in a check unless you restore it.** The hit-test check originally
scrolled each popover's scroll area to both ends to reach controls below the fold. That
perturbed the cell's layout state, and a later assertion about the action bar's height then
read 303px instead of 32px — a failure in a check that had nothing to do with the change.
Scrolling in normal use does not have this effect; it was purely the test's own state
leaking forward. The check now leaves scroll positions alone and skips controls that are
genuinely below the fold, which records the 41 controls it actually covered instead of
claiming more.

## Why the camera's own bindings have to be off

vispy's turntable binds **right-drag to a zoom**, and the schema gives that button to pan.
Handling the schema *afterwards* cannot undo it, because the scene delivery rewrites
`handled` on the way out — by the time any later handler runs, the camera has already
zoomed and its `handled` has been restored to false. Two handlers, two verdicts, one
camera. A camera with bindings on is a camera that has to be argued with.

vispy's `Shift`+right-drag (change fov) went with them. The volume camera is orthographic —
`fov=0.0` — so that binding had nothing to change, and the button is spoken for.

## Why the schema hangs off the canvas

vispy only forwards a viewbox event when `visual_at()` found something under the pointer,
so a schema routed through the viewbox drives the camera over the point cloud and does
nothing in the gaps between points. The engine's own mouse handling therefore connects to
`canvas.events`, which the backend emits unconditionally, and the previous viewbox-level
pan handler is gone.

## Why a drag is anchored at its press

A gesture that accumulates per-move deltas cannot be undone: dragging back to where the
button went down leaves the camera somewhere else, because the arithmetic has already been
spent.

The pan was the one that got this wrong before, and it is worth naming because it looked
correct. It passed the offset from the press *into a translation* every move, so a drag
delivered as four move events panned four times as far as the pointer went — a pan that
accelerated with the mouse's frame rate, fastest exactly when you moved fastest. `_pan_to`
(total, from the anchor) and `_pan_screen` (incremental, for the keys, which apply it
once) are separate methods on purpose: the keys want a delta, the drag wants a position,
and sharing one method is how the two got confused.

Two actions driving one camera is a mode, and it is not one anyone can read off the screen,
so the first button down owns the gesture and the rest are ignored. The pointer passing
over the canvas with nothing pressed is a hover, not a drag.

A gesture also has to survive a release it never receives. If the window loses focus
mid-drag the release does not arrive, and the next press has to notice that its
predecessor's button is gone — otherwise the new drag resumes from an anchor the pointer
left long ago and the camera jumps.

## Why the zoom is bounded

A drag is continuous, so without a bound one fast sweep puts the camera 10^60 inside a
single point — a 20 000-pixel drag reaches `exp(0.007 * 20000)`, and removing the clamp is
measured at `8.8e60` in the checks — and the only way out is a long crawl back. The bound
is reached by holding still at the end of a sweep, never by overshooting and snapping back,
which is what keeps the gesture continuous where it is still in range.

One pixel of drag moves the zoom by 0.7% — a number that means nothing, which is what
makes it fractionless: there is no unit to be a whole number of. A notch and a rate are
different quantities, and a single "zoom speed" serving both would have to be wrong for one
of them.

## Why a schema rots from the default

There is no fallback gesture and no "anything that is not a rotate pans". The back and
forward buttons are unbound and asserted unbound, because a default is how a schema rots:
someone adds a row, and the old binding survives underneath it as behaviour nothing
documents.

## Why the mode toggle reads the live mode

The label is the mode that is live, not the action that would follow, so the button and its
check state always agree — a checked button reading `Regular` would be two sources of truth
about one thing. The full mode names live in the tooltips, because the bar is a 30px strip.
The label changes between two words of different lengths, so the width is measured across
both from the font actually installed, like the view cluster's; a hard-coded width here
would clip `Free-Fly` and read as a font bug.

`_sync_mode_label` reads the canvas's `is_fly` because the canvas is the single authority —
it is what the schema's handlers bail on.

## Why `keys=None`

vispy's `keys="interactive"` preset binds **F11 to fullscreen** and **Escape to close the
canvas**, and its handler does not consult `event.handled` — so a binding that the engine
merely outranks still fires. F11 would take the window fullscreen and Escape would close the
app while the engine believed it had switched modes. `_on_key` owns all four keys, and
`F11` and the bar's toggle are the same action by construction because the key handler calls
`self.mode_toggle.click()`.

## Why the arrows came back, and why the case belongs to the engine

The arrows were briefly retired on the argument that one key doing two jobs across a mode
switch ("pan" in Regular, "strafe" in Free-Fly) is confusing — and the result was that a
hand pressing both keys concluded the keyboard was broken. It was: **WASD was already
broken**, for a reason nothing to do with the arrows.

vispy's Qt backend translates a printable key with `chr(<Qt key code>)`, and its `KEYMAP`
holds modifiers, arrows, navigation, editing and function keys but **no letters at all** —
so pressing `a` arrives as `Key('A')`. A pan table written in lower case therefore never
matched anything.

The tell is that WASD *flew* in Free-Fly: vispy's own `FlyCamera` keymap is written in
**upper** case (`'W'`, `'A'`, `'S'`, `'D'`), so it matched, while the engine's table did
not. Two tables, opposite cases, and only one of them worked. `_on_key` now lower-cases a
single-character key name, which is one line and cannot drift the way a table of upper-case
keys would.

**The check has to send the key the platform sends.** The pan keys used to be delivered as
a hand-made `key.name == "a"`, so the check exercised a key Qt never produces and passed.
`main.py`'s `_qt_key` mirrors vispy's `_keyEvent` translation exactly, and every pan-key
check goes through it.

Opposed keys are exact negatives, and each arrow is asserted equal to its letter — not
merely "both move something", which an alias with a flipped sign would also pass.

## Why the pan keys read in the camera's sense

The camera's screen frame at `az=0, el=0` is `right = +X`, `up = +Z` (vispy's turntable
looks along `+Y` with `+Z` up), so a pan along `ds[1]` translates `camera.center` in `z`,
and the content moves the *other* way — pressing `Up` slid the scene down. The signs now
read as the camera travelling toward the key: `Left` moves `center` in `-X`. The previous
table did the reverse, which is the "content follows the pointer" convention and is why the
keys felt inverted against the camera. Both readings are defensible in isolation; they are
opposites, so exactly one of them can be in the table.

Reading `camera.center` directly is deliberate — projecting a point to screen space under
the offscreen GL path silently reports zero for the `z` axis.

## Why both modes agree on up

The fly camera used to declare `up='+y'`, the K axis, while the turntable already rendered
`+z` upwards, so the two cameras disagreed about what "up" meant and switching modes rolled
the volume by about 81 degrees from the view the user had just chosen. Measured: the `+z`
axis had a screen-up component of **+1.00 in Regular and +0.16 in Free-Fly**, and `+y` had
+0.00 and +0.86. That was the "free-fly tilts the view axis" report.

`FLY_EAST` is written down rather than picked out of the air: it only fixes where yaw reads
zero, and the angles are re-anchored on every press, so it is not observable.

## Why free-fly look is measured rather than remembered

Holding the left button steers. Three properties were wrong before, and each has the
measurement that caught it.

**The delta is in screen pixels.** `SceneMouseEvent.pos` is the mouse mapped through the
*camera's* transform, so it is a scene-space point whose size depends on where the camera
looks and how far away the scene is. Differencing it turned a **zero-pixel** move into a
**118-degree** swing, and 40 pixels of real travel into 61 degrees back the other way —
changing again once the camera had flown somewhere. `event.mouse_event.pos` is the raw
pixel.

**The angles are re-anchored on every press**, not carried between drags. They are a
parameterisation, so anything that turned the view in between — entering Free-Fly, a
view-snap, the camera's own look keys — is picked up by the next press instead of being
snapped back by the first mouse move.

**The direction each mouse axis turns is measured, not remembered.** The look is a
`(yaw, pitch)` accumulator, so the sign that turns "drag right" into "look right" falls out
of the *handedness* of the parameterisation, which falls out of which axis is up. That is a
trap rather than a fact: with the horizon at `+y` the yaw had to be applied backwards, and
moving it to `+z` — the fix above — silently inverted the look instead of leaving it alone.
So `_calibrate_look` perturbs each angle on every press and keeps the sign that moves the
forward toward the camera's own screen-right (yaw) and screen-up (pitch). The pitch is then
applied negated, because screen y grows downward. Verified by flipping `FLY_UP` to `+y`
again: the look still reads correctly on both axes, which is the whole point of deriving it.

**The pitch is clamped to `MAX_ELEVATION_DEG`.** The pitch axis of a world-up convention is
`fwd x world-up`, which is undefined when the view *is* world-up. Clamping the *angle* keeps
the singularity out of reach: at the limit the view simply stops. Clamping the geometry
afterwards — rotating back by the overshoot — does not work, and the reason is worth
recording: the axis is still nearly degenerate at 89°, so the next step became a roll and
the view bounced between −89 and −81 degrees forever.

### The whole of the harsh jumping was one helper

`_quat_from_forward` is the one forward-to-quaternion mapping, and the reason the look goes
through it. A near-identical twin, `_quat_from_axes`, took the axes as arguments and stacked
them as *columns* with no determinant guard; it did not produce the forward it was given —
asking for `(0.819, 0.506, -0.269)` came out as `(-0.041, -0.363, 0.931)`, **a 118-degree
error**. That number *is* the zero-pixel jump above. `_quat_from_forward` rows the axes,
flips `r` when the determinant goes negative, and is the path that has always looked right.

## Why the hint exists, and where it can go

Free fly is a mode you can get *stuck* in — the cursor is free, so nothing on screen says
you are flying except this — and the way out is a key, so the key has to be on screen.

The rule bar sits along the bottom edge, so the hint rides in a transparent host lifted a
bar-height above it. It shares the grid cell rather than taking a row, because a row would
resize the canvas, and resizing the canvas moves the camera — the hint would jolt the view on
the way in. It is mouse-transparent, like the inspector: an overlay that eats clicks is worse
than the confusion it prevents.

## Why the corner overlays float, and how the lift is made

The bar, the hint, the rule bar and the inspector all share that one cell. The rule bar
sits along the bottom edge, so a bottom-anchored overlay would sit underneath it. Each
bottom-corner overlay is wrapped in a transparent host whose layout carries a bottom margin
equal to the bar's height plus a gap: the host pins to the cell bottom and its child rides
above the bar. The count box introduces a second step on the right — it takes the corner
with a small margin, and the inspector's lift is the box's height plus a gap on top of the
bar's, so the two right-corner boxes never overlap. The hint keeps the single bar lift on
the left.

## Why the inspector does not branch on the view mode

The payload used to branch: the intrinsic Moment-Fibre view got the exact fibre and the
moments, every other view a cheaper form whose y carried an omega offset instead. Two
reasons that was wrong — the moment lines describe the *point*, not the projection, so they
belong to whichever view you happen to be in; and a readout that changes with the view mode
is a readout you have to re-learn, the same `n` in a different format depending on a control.
