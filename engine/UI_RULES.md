# Engine UI rules

Scope: this file governs the **engine** only, i.e. everything under `engine/`
(`ui_main.py`, `main.py`, `vispy_canvas.py`, the popovers, the action bar, the
inspector, the rule field). It does not govern the notebooks, the figures or
anything else in the repository. There is no other UI in this project, so
"the engine" is the whole interface.

## 1. One font, one size, and it is the inspector's

The whole engine uses a single monospaced family **at a single size**, declared
once as `UI_FONT_FAMILY` and `UI_FONT_PT` in `engine/ui_main.py`.

The rule is **one family and one size for the entire engine UI, set by the
inspector**. The inspector was already monospaced and it stays the reference:
nothing else gets a different typeface, and nothing gets a proportional face
"just for a heading".

Why monospace, rather than accepting the platform default: almost everything
this UI prints is a number, a prime, an exponent, a log or a coordinate. In a
proportional face those do not line up, so a row of them cannot be read as a
row. Monospace also means a value in the inspector and the same value in a
popover occupy identical width, which is what makes the two comparable at a
glance.

The generic family name `monospace` is used deliberately. It resolves to
whatever fixed-pitch face the platform provides, so the engine inherits a font
that is guaranteed to exist and guaranteed to be monospaced. Naming a concrete
family would look tidier and break the moment that font is missing, and it
would also leave the inspector on a different face from the rest of the panel,
since the inspector's rule resolves the generic name.

**Size is uniform too: 8pt everywhere, including the bar.** Size used to vary
by role — 7pt in the bar, 8pt in the rule field and the inspector — and that
read as an inconsistency rather than as a hierarchy, because the bar holds no
long text and nothing there needed to be smaller. There is no long-text or
dense-table exception in this UI, so the exception was not earning anything.

### How it is applied

Three places, and all three are needed:

1. `apply_ui_font()` in `ui_main.py`, called from both entry points in
   `main.py`, sets the application font and size. This covers every widget that
   does not ship a stylesheet of its own.
2. `UI_QSS`, set on the window so it cascades to every child, names the family
   and size in each of its rules.
3. `apply_ui_font()` also sets `StyleHint.Monospace` and `setFixedPitch(True)`,
   so a widget asking for a non-installed family still falls back to something
   monospaced rather than to a proportional default.

Point 2 is not decorative. Qt merges stylesheet font properties over the
widget's font, and that merge is partial: a rule setting only `font-size`
happens to keep the inherited family in the current Qt, but relying on that is
depending on an implementation detail rather than on a stated rule. Naming the
family in the rule makes each widget self-describing. **When adding a new
stylesheet, name the family and the size in it.**

### Fixed pixel sizes are measured, never guessed

A button's fixed width must come from `QFontMetrics(widget.font())
.horizontalAdvance(label)`, not from a number typed into `setFixedWidth`.
The view cluster is the worked example: its four buttons are uniform width,
sized to the longest label ("Front X/Z", 59px) plus padding, giving 73px. When
the labels were the older short ones ("Top", "Left") a hard-coded 38px was
enough; the moment the labels grew, the hard-coded width would have clipped
them, and the clipping would have looked like a font problem rather than a
sizing one.

The reason this belongs under the font section: a hard-coded width is a font
assumption in disguise. It is valid for exactly one `UI_FONT_PT` and exactly
one label, so it silently contradicts the "one size" rule above. **If a label
can grow, derive the width.**

## 2. One palette, and it is dark

Every colour is a token in `ui_main.py`. There are no colour literals in the
chrome, and the panel background is a single value used by every frame,
popover, bar and overlay.

The palettes were previously three near-identical darks — `rgba(20,26,36,190)`
for the overlays, `rgba(20,26,36,205)` for the rule bar, `rgba(16,21,30,238)`
for the popovers. That is the worst case: too similar to read as a family,
different enough to look like an accident. They are now one `UI_PANEL_BG`.

### Text is always light

This is a dark UI. The platform default is black text on a near-white window,
which is unreadable here, and that is exactly what several widgets were
actually doing before these tokens existed. Every text colour is a light tint
of the panel, verified against it:

| token | on `UI_PANEL_BG` | used for |
|---|---|---|
| `UI_TEXT_STRONG` `#e8eef7` | 14.8:1 | headline, the inspector's own text |
| `UI_TEXT` `#cfe3ff` | 13.2:1 | ordinary text |
| `UI_TEXT_DIM` `#8fa3bf` | 6.7:1 | secondary text, still fully legible |
| `UI_ACCENT` `#7fb0ff` | 7.9:1 | focus ring, checked indicator |

`UI_TEXT_DISABLED` is exempt from the text contrast rules but is still chosen
to be visible. The panel is translucent, so the worst case is not the canvas
behind it but a bright point passing behind: at the shipped alpha the dimmest
text still measures 5.9:1 against pure white, so no geometry can wash it out.

### Panel fills are scoped by object name, never by `QFrame`

A rule of the form `QFrame { background: ... }` also matches every `QFrame`
*inside* the panel, and `QPlainTextEdit` and `QScrollArea` are `QFrame`
subclasses. That put the panel fill on top of the text fields, so a field
rendered exactly the same colour as the panel it sat on and stopped reading as
a field at all. Panel fills are therefore written as `#actionBar`, `#popover`,
`#ruleBar`, `#inspector`, `#viewSnaps`, and grouping frames that must stay
invisible are named too (`#barTools`, `#barCluster`).

**Do not introduce a blanket `QFrame` background rule.**

## 3. An interactive field must look interactive

Anything you can click, type into or scroll gets **a lighter border** — 1px
`UI_BORDER_INPUT` `#5f7799` at rest, 2px `UI_BORDER_FOCUS` `#8fb4e8` on focus —
and a fill one step lighter than the panel, `UI_FIELD_BG` `#202a3b`.

The border is the point, not the fill. A checkbox indicator and a spin box are
only about twelve pixels across, so at that size the fill is nearly invisible
and the boundary is what tells you the thing is a control. The resting border
measures 3.15:1 against the field and the focus border 8.1:1 against the panel,
both above the 3:1 that WCAG asks of a UI boundary.

Rules that follow from this:

- A field's fill is never the panel's fill. If they match, it is a label.
- Focus is a change in the border (colour *and* weight), not a colour shift
  alone, so it is visible without relying on colour vision.
- Checkbox and radio indicators get the same border as a text field, with the
  checked state filled in `UI_ACCENT` — the tick is the accent on a dark well,
  not a platform glyph.
- Scrollbars are styled too. A default light scrollbar is a bright bar down the
  middle of a popover, which is the same defect as a light text field.
- Disabled controls keep a visible border and use `UI_TEXT_DISABLED` for text;
  they do not simply disappear into the panel.

## 4. A popover must not eat clicks on its own controls

A popover dismisses when you click outside it, so it has to answer "is this
point inside me?" correctly. Getting that wrong does not look like a styling
fault: the panel opens, and then the first click on any control inside it makes
it vanish, which reads as "the control is broken" rather than as a hit-test
fault. That is exactly how it presented — Layers, Omega-Filter and every other
popover with an input appeared unusable.

**Never compare `geometry()` against a point from `mapFromGlobal`.** They are
in different coordinate spaces:

- `mapFromGlobal(p)` returns a point in the widget's **own** coordinates, where
  its top-left is `(0, 0)`.
- `geometry()` is the widget's rect in the **parent's** coordinates, so its
  top-left is the widget's position within the parent.

Testing `geometry().contains(mapFromGlobal(p))` therefore compares an offset
against a position. The popover sits several hundred pixels right of the
parent's origin, so every point inside it came back outside, and the click-away
handler closed the panel on the first press. Use `rect()`, which is the
widget's own extent in the space `mapFromGlobal` actually returns.

This applies to any containment test in the engine, including the trigger
button's own test in the click-away handler. `QRect.contains` excludes the
right and bottom edges, which is fine for a click test.

## 5. Enforced by tests

`--uitest` fails if any of the above is broken. These are not decoration; each
one has been mutation-tested by breaking the thing it guards and confirming the
failure. (The mouse schema of section 7 and the two view modes of section 8 each
have their own list at the end of their section, and the same mutation-test
discipline — including what they deliberately do *not* assert.)

- "every visible widget is at the one font size" — walks every visible widget
  in the window and compares `font().pointSize()` to `UI_FONT_PT`.
- "every chrome widget resolves to the one engine font" — samples the bar
  buttons, the mode and display radios, the rule field, the rule status and the
  inspector, and compares the family Qt *actually resolved* (`QFontInfo`), not
  the one that was requested.
- "every popover's hosted widgets use the same font" — opens all six popovers
  and samples every visible descendant, because popovers host checkboxes, spin
  boxes, line edits and scroll areas that the bar never shows.
- "no panel renders a light block, and every control shows its field fill" —
  grabs all six popovers and counts actual pixels. A *near-white, unsaturated*
  area of any size is a failure, which is the signature of the platform's
  light theme leaking in; each popover must also show both the field fill and
  the input border. Pixels, not the palette, because the two disagree for
  transparent widgets.
- "an input field's fill is the field fill, not the panel's" — samples the
  fields while their popovers are open and compares the rendered interior
  against the panel token.
- "every on-screen control inside a popover is inside its hit test" — opens
  each popover and asserts that `contains_global` accepts the centre of every
  visible text field, spin box, text area and checkbox. This is the regression
  test for section 4.

Two notes on how these were built, both worth keeping in mind:

- **Assert that you sampled something.** The field check and the popover font
  check were both vacuous at first. The field check sampled only widgets in
  *closed* popovers, which grab as empty, so it inspected nothing and passed;
  the font check passed because it had found no popover to open. Both now
  assert a count (`sampled=`, `popovers=6`) and both fail loudly when the
  field fill is removed, reporting `#ffffff` and `#efefef`, the original
  defect.
- **Do not mutate layout in a check unless you restore it.** The hit-test check
  originally scrolled each popover's scroll area to both ends to reach
  controls below the fold. That perturbed the cell's layout state, and a later
  assertion about the action bar's height then read 303px instead of 32px —
  a failure in a check that had nothing to do with the change. Scrolling in
  normal use does not have this effect; it was purely the test's own state
  leaking forward. The check now leaves scroll positions alone and skips
  controls that are genuinely below the fold, which records the 41 controls it
  actually covered instead of claiming more.

## 6. Related conventions worth keeping

- **One source of truth per value.** `UI_FONT_FAMILY`, `UI_FONT_PT` and the
  colour tokens are imported rather than retyped, so a change is one edit.
  Follow this for anything else that appears in more than one stylesheet.
- **Prefer the generic family over a named one** for the reason given above.
- **Stylesheets are additive and scoped.** An overlay appends only the rule it
  needs (`OVERLAY_FRAME_QSS + OVERLAY_BUTTON_QSS`) rather than restating a
  whole panel, so adding a token to a constant updates every host at once.
- **When adding a widget type,** give it a rule in `UI_QSS`. A type with no rule
  inherits the platform's light theme, which is how the spin boxes and
  checkboxes ended up as white blocks in a dark UI.
- **A control that cannot change anything does not belong in the bar.** The
  √K toggle is the case in point. It was a two-radio cluster re-expressing Y
  as `sqrt(K)`, and `sqrt` is strictly increasing, so it preserved the rank
  order of every point and mapped all 99 colliding K values to the same 99
  colliding points: it could not reveal structure that was not already
  visible. What it did do was compress the Omega layers the engine stratifies
  on, by 17–49% for every Omega ≥ 4, which made the layering harder to read.
  It has been removed, along with the `K`/`K_raw` split it forced, and
  `axis_column("K")` is now the raw statistic that `ui_main` and
  `vispy_canvas` both read.
- **A control that duplicates a gesture the engine already owns does not belong
  in the bar either.** The `Pan` toggle was the case in point, and it is the
  √K rule one step further on: a control that *could* change something, but
  only something already changed elsewhere. Once the mouse schema landed,
  right-drag panned and `Shift`+left-drag panned, so all the toggle did was
  re-point the left button at a gesture the schema had already routed — a
  second place to change one decision, able to contradict the table without the
  table knowing. `Reset` went with it for the same shape of reason: the snap
  cluster already re-fits the zoom from every one of its four buttons, so
  `Reset` was the only button that re-fitted *and* kept the current angle, a
  difference nobody asks for by name, and `Default` covers the remaining case.
  Both removals are asserted as *absent*, not merely unused — re-adding either
  button to the bar fails a check, because a dead control is a promise with
  nothing behind it and "no longer connected" is invisible from the outside.
- **The pan keys move the camera, not the content.** `Left` / `Right` / `Up` /
  `Down` (and their `a` / `d` / `w` / `s` aliases) drive
  `VolumeWindow._pan_screen`, whose `ds` is a screen displacement in *pixel*
  convention: `ds[0] > 0` moves the content right, `ds[1] > 0` moves the
  content **down**. Because the same helper serves the right-drag pan of
  section 7, where "positive follows the pointer" is what you want, the table is
  read in that same sense: `Right` is `+x` and `Up` is `-y`.

  What was wrong before was the *other* half of the chain. The camera's screen
  frame at `az=0, el=0` is `right = +X`, `up = +Z` (vispy's turntable looks
  along `+Y` with `+Z` up), so a pan along `ds[1]` translates `camera.center` in
  `z`, and the content moves the *other* way — pressing `Up` slid the scene
  down. The signs now read as the camera travelling toward the key: `Left`
  moves `center` in `-X`. The previous table did the reverse, which is the
  "content follows the pointer" convention and is why the keys felt inverted
  against the camera. Both readings are defensible in isolation; they are
  opposites, so exactly one of them can be in the table.
- **`--uitest` pins the pan table's coherence,** not its direction: every pan
  key must move the camera, each WASD alias must equal its arrow, opposed keys
  must be exact negatives, and `Up` must differ from `Left`. A test cannot
  assert that `Left` matches what a person sees on screen, so the direction
  above is documented here and the coherence is asserted. Reading
  `camera.center` directly is deliberate — projecting a point to screen space
  under the offscreen GL path silently reports zero for the `z` axis.
- **Name a control for the thing it acts on, in the frame the reader is
  looking at.** The camera cluster was six compass faces — `Top`, `Bottom`,
  `Left`, `Right`, `Fwd`, `Back` — which is two views of each of the three
  coordinate planes, and compass names need a reference frame the canvas never
  provides. It is now one button per plane (`Top X/Y`, `Side Y/Z`,
  `Front X/Z`) plus `Default`, where the axis pair in the name is the pair the
  button actually puts on screen. The mapping is derived from the turntable
  camera's own definition — it looks along +y at zero, elevation turns about
  the scene x-axis and azimuth about the z-axis — not chosen to look right.
  The fourth was called `Home`, which is a place rather than a thing: it is the
  engine's default view, it is the only button here that is not an axis pair,
  and it is the way back from the other three, so it is named `Default`.
- **Removing the nav Reset cost nothing, because the snap cluster already
  re-fits the zoom.** `_on_cube_view` calls `reset_view()` for *every* snap,
  not just the oblique one, so any of the four is a way out of a zoom the
  wheel has made unusable. `Reset` was the only button that re-fitted and kept
  the current angle, which is a difference no user asks for by name; with
  `Default` in the cluster the remaining gap is the angle, and `Default` is
  exactly that. Asserted: click all four from a deliberately halved scale
  factor and every one lands on the same re-fitted value. Mutating
  `_on_cube_view` so only `Default` re-fits is caught.
- **`--uitest` holds the view cluster to its declared angles.** The labels
  promise an axis pair, so the test clicks each button and compares
  `(azimuth, elevation, roll)` against the table. Counting buttons cannot see
  a name that has drifted from the camera it drives; this can, and reports
  which one is off.

## 7. One mouse schema, and it is declared

The mouse is not a control surface to be configured per widget. It is one
contract, written once as `MOUSE_SCHEMA` in `ui_main.py`, and it is this:

| input | action | what it moves |
|---|---|---|
| left-button + move | **rotate** the coordinate system / volume | `azimuth`, `elevation` |
| wheel, one notch per click | **zoom in / out**, stepped | `scale_factor` |
| wheel button + move | **fractionless zoom in / out** | `scale_factor` |
| right-button + move | **pan** | `center` |

The table is the dispatch (`_schema_action` reads `MOUSE_SCHEMA_BY_BUTTON`),
the nav cluster's tooltip is generated from it (`MOUSE_SCHEMA_SUMMARY`), and
`--uitest` takes its button ids from it. There is no second place where a
gesture is decided, and no help text that is not the table.

`button` in the table is *vispy's* mouse id, not Qt's: **1 left, 2 right, 3 the
wheel button**. Qt numbers the wheel button 4, so a binding written against Qt
constants silently lands on the wrong button. The wheel *scroll* carries no
button at all, which is why its row is 0 — and why the wheel row and the
wheel-button row are both in the table rather than one replacing the other:
stepped and continuous zoom are different gestures, and the schema has both.

### "Fractionless" means a rate, not a step

The two zoom gestures are not the same gesture at two sensitivities. The wheel
is **stepped**: a fixed factor (`ZOOM_NOTCH`) per click, so it can be repeated
by count and undone by counting back. The wheel-button drag is **continuous**:
the factor is `exp(ZOOM_DRAG_PER_PX * pixels)`, so the response to the pointer is
a rate and is proportional at every scale. One pixel of drag moves the zoom by
0.7% — a number that means nothing, which is what makes it fractionless: there
is no unit to be a whole number of.

These are two constants, not one. A notch and a rate are different quantities,
and a single "zoom speed" serving both would have to be wrong for one of them.

### A drag is anchored at its press, never at its last event

The press records the camera state (angles, scale, centre, press position) and
every move recomputes from *that*. A gesture that accumulates per-move deltas
cannot be undone: dragging back to where the button went down leaves the camera
somewhere else, because the arithmetic has already been spent. The scale factor
and the centre both round-trip exactly, which is the property worth having on a
gesture you cannot count.

The pan was the one that got this wrong before, and it is worth naming because
it looked correct. It passed the offset from the press *into a translation*
every move, so a drag delivered as four move events panned four times as far as
the pointer went — a pan that accelerated with the mouse's frame rate, fastest
exactly when you moved fastest. `_pan_to` (total, from the anchor) and
`_pan_screen` (incremental, for the keys, which apply it once) are separate
methods on purpose: the keys want a delta, the drag wants a position, and
sharing one method is how the two got confused.

Only one gesture is live at a time. The first button down owns it; a second
button pressed alongside it is ignored, because two actions driving one camera
is a mode, and it is not one anyone can read off the screen. A move whose
button is no longer held ends the gesture: the pointer passing over the canvas
with nothing pressed is a hover, not a drag.

A gesture also has to survive a release it never receives. If the window loses
focus mid-drag the release does not arrive, and the next press has to notice
that its predecessor's button is gone — otherwise the new drag resumes from an
anchor the pointer left long ago and the camera jumps. The press therefore
drops a gesture whose button is not in the press's own `buttons`, and starts
its own.

### The camera answers no mouse of its own

`VolumeCanvas.__init__` sets `turntable.interactive = False`. This is not
tidiness; it is the only way there can be one authority:

- vispy's turntable binds **right-drag to a zoom**, and the schema gives that
  button to pan. Handling the schema *afterwards* cannot undo it, because the
  scene delivery rewrites `handled` on the way out — by the time any later
  handler runs, the camera has already zoomed and its `handled` has been
  restored to false. Two handlers, two verdicts, one camera.
- A camera with bindings on is a camera that has to be argued with. Turning
  them off makes the table the whole of the mouse's behaviour, and it is
  assertable: `--uitest` checks the flag directly.

The keyboard is unaffected. `BaseCamera.viewbox_key_event` is not gated on
`interactive`, so Backspace still resets the view.

### The schema is connected at the canvas, not at the viewbox

This is the less obvious half, and it is the reason the schema works over empty
canvas. vispy only forwards a viewbox event when `visual_at()` found something
under the pointer, so a schema routed through the viewbox drives the camera over
the point cloud and does nothing in the gaps between points. The engine's own
mouse handling therefore connects to `canvas.events`, which the backend emits
unconditionally, and the previous viewbox-level pan handler is gone.

`position="first"` on every one of those connections is what keeps a drag from
also driving the hover inspector.

### The zoom is bounded

`ZOOM_SCALE_MIN` / `ZOOM_SCALE_MAX` clamp the scale factor on both zoom paths.
A drag is continuous, so without a bound one fast sweep puts the camera 10^60
inside a single point — a 20 000-pixel drag reaches `exp(0.007 * 20000)`, and
removing the clamp is measured at `8.8e60` in the checks — and the only way out
is a long crawl back. The bound is reached by holding still at the end of a
sweep, never by overshooting and snapping back, which is what keeps the gesture
continuous where it is still in range.

### Pan aliases do not add buttons to the table

`Shift`+left-drag pans instead of rotating. It is not a row, because it adds no
button: it re-points the left button the table already gives to rotation.
`MOUSE_PAN_ALIASES` names it, the tooltip prints it, and the test drags with it
— asserting both halves, since the alias is only meaningful against what it
overrides: plain left-drag rotates and does not pan, `Shift`+left-drag pans and
does not rotate. (`Shift` is compared as `keys.SHIFT`, not the string
`"shift"`, so a real vispy `Key` and a plain string modifier both match.)

It was joined by a second alias, the bar's `Pan` toggle, and the toggle was
removed once the schema landed. With right-drag panning and `Shift`+left-drag
panning, all the toggle did was re-point the left button at a gesture the
schema had already routed — a second place to change one decision, and a
control that could contradict the table without the table knowing. That is the
"cannot change anything" test from section 6 applied to a control that *could*
change something: the something was already covered. Asserted as absent, not
merely unused: re-adding a `Pan` button to the bar fails the check.

vispy's `Shift`+right-drag (change fov) went with the camera's bindings. The
volume camera is orthographic — `fov=0.0` — so that binding had nothing to
change, and the button is spoken for.

### The mode toggle names the mode that is live

The nav cluster is one control: a checkable button reading `Regular` or
`Free-Fly`, declared once as `VIEW_MODES` with the label *and* the tooltip per
mode. The label is the mode that is live, not the action that would follow, so
the button and its check state always agree — a checked button reading
`Regular` would be two sources of truth about one thing. The full mode names
(`Free-Fly-Mode`, `Regular mode`) live in the tooltips, because the bar is a
30px strip.

The label changes between two words of different lengths, so the width is
measured across both from the font actually installed, like the view cluster's
(`QFontMetrics`, not a typed-in number). Asserted, because a hard-coded width
here would clip `Free-Fly` and read as a font bug.

`_sync_mode_label` reads the canvas's `is_fly`, not the button's check state,
so the canvas is the single authority — it is what the schema's handlers bail
on. The two cannot actually diverge today, because `_on_fly_mode` is the only
writer of the mode, so **this is a statement about which flag is the source and
no test can catch it**: mutating the sync to read the button passes. It is
documented for the same reason the pan keys' direction is (section 6) rather
than asserted — a test cannot see which of two identical answers you meant.

### A button the schema does not name is dead

There is no fallback gesture and no "anything that is not a rotate pans". The
back and forward buttons (vispy ids 4 and 5) are unbound and are asserted
unbound, because a default is how a schema rots: someone adds a row, and the
old binding survives underneath it as behaviour nothing documents.

### Free fly is exempt, and says so

Free fly is not orbiting a volume, so `rotate` / `pan` / zoom do not describe
it: it flies (`WASD`, Space, Shift), mouse-drag turns the head, and the wheel
dollies forward. Its camera stays interactive, the orbit schema is inert while
fly is on, and the nav tooltip says which control set is live. The exemption is
asserted in both directions — inert in fly, live again after leaving it.

### Enforced by tests

`--uitest` pushes real vispy events through `canvas.events` (not straight into a
handler, so the wiring and the event objects are exercised too) and holds:

- the orbit camera is non-interactive;
- left-drag moves the angles by the declared rate **and nothing else**;
- the wheel moves the scale by a whole number of notches, reverses by counting
  them back, and touches no other property;
- a wheel-button drag is continuous (its factor is not a power of the notch),
  depends on distance rather than on the number of move events, and returns to
  the press scale exactly;
- right-drag moves the centre **and nothing else** — a pan that also orbited
  would pass a "did something move" test — travels the same distance whether
  the drag arrives in one move event or four, returns to the press centre
  exactly, and uses both screen axes;
- `Shift`+left-drag pans while plain left-drag rotates — both halves, since the
  alias is only meaningful against what it overrides;
- with two buttons down the first one keeps the drag, a move with nothing held
  moves nothing, and a press with no release in between re-anchors rather than
  stacking on the stale gesture;
- an unnamed button moves nothing;
- a long sweep stops at both declared bounds;
- every declared gesture is named in the help, no two buttons share an action,
  and every declared action is one the dispatch implements;
- the schema is inert in free fly and live again after it.

Each was mutation-tested: re-enabling the camera's own bindings, giving the
right button to zoom, quantising the drag zoom into notches, making
`Shift`+left-drag rotate, removing the zoom clamp, un-anchoring the drag
(accumulating per-move deltas), un-anchoring the pan, flattening the pan to one
axis, letting a second press steal the gesture, letting a buttonless move keep
one, re-adding a `Pan` button, and making only `Default` re-fit the zoom — each
fails at least one check and names it.

One claim in this section is **not** mutation-testable, and is documented rather
than asserted: which flag the mode toggle's label is read from (§7, "The mode
toggle names the mode that is live"). Two flags that cannot diverge are
indistinguishable to a test, so the check that swapping them passes is the
honest record.

## 8. Two view modes, and the engine owns both its keys

There are two cameras and one way in and out of each. `VIEW_MODES` declares
the pair, the key that switches between them, and what each mode's help says.

| | Regular | Free-Fly |
|---|---|---|
| camera | turntable, orthographic | first person, `fov=50` |
| up axis | `+z` (vispy's default) | `+z` (`FLY_UP`) — the same one |
| mouse | the schema of §7 | hold left to look; wheel dollies |
| `WASD` | pans the volume | flies |
| arrows | pan (with WASD) | strafe |
| `Space` / `Shift` | nothing | ascend / descend |
| way out | `F11` or the bar's toggle | `F11`, `ESC`, or the bar's toggle |

`F11` and the bar's toggle are the same action by construction, not by two
functions agreeing: the key handler calls `self.mode_toggle.click()`, so it goes
through the button's `toggled` signal into `_apply_view_mode`, which is also
where a click arrives. There is no second path that could apply a mode the first
path does not.

### The engine owns F11 and Escape, and it has to

The canvas is built with `keys=None`, not vispy's `keys="interactive"`. That
preset binds **F11 to fullscreen** and **Escape to close the canvas**, and its
handler does not consult `event.handled` — so a binding that the engine merely
outranks still fires. F11 would take the window fullscreen and Escape would
close the app while the engine believed it had switched modes.

`VolumeWindow._on_key` therefore owns all four, and `Escape` escalates rather
than being one behaviour: leave free-fly, else close a popover, else close the
window. The last step is deliberately not asserted, because closing the window
under test would end the run.

### Regular mode pans with WASD *and* the arrows, and the case is the engine's

Both, as two names for one table. The arrows were briefly retired here on the
argument that one key doing two jobs across a mode switch ("pan" in Regular,
"strafe" in Free-Fly) is confusing — and the result was that a hand pressing
both keys concluded the keyboard was broken. It was: **WASD was already broken**,
for a reason nothing to do with the arrows. See below.

**The case belongs to the engine, not to the table.** vispy's Qt backend
translates a printable key with `chr(<Qt key code>)`, and its `KEYMAP` holds
modifiers, arrows, navigation, editing and function keys but **no letters at
all** — so pressing `a` arrives as `Key('A')`. A pan table written in lower case
therefore never matched anything.

The tell is that WASD *flew* in Free-Fly: vispy's own `FlyCamera` keymap is
written in **upper** case (`'W'`, `'A'`, `'S'`, `'D'`), so it matched, while the
engine's table did not. Two tables, opposite cases, and only one of them worked.
`VolumeWindow._on_key` now lower-cases a single-character key name, which is one
line and cannot drift the way a table of upper-case keys would.

**And the check has to send the key the platform sends.** The pan keys used to
be delivered as a hand-made `key.name == "a"`, so the check exercised a key Qt
never produces and passed. `main.py`'s `_qt_key` mirrors vispy's `_keyEvent`
translation exactly, and every pan-key check goes through it. Asserted, so the
reason is on the record: the delivered `key.name` really is `"A"`, and the pan
still happens.

Opposed keys are exact negatives, and each arrow is asserted equal to its
letter — not merely "both move something", which an alias with a flipped sign
would also pass.

### Both modes agree on which way is up

`FLY_UP` is `+z`, the Omega layer axis, and **the turntable already rendered
`+z` upwards** — vispy's default `up='+z'`. The fly camera used to declare
`up='+y'`, the K axis, so the two cameras disagreed about what "up" meant and
switching modes rolled the volume by about 81 degrees from the view the user had
just chosen. Measured: the `+z` axis had a screen-up component of **+1.00 in
Regular and +0.16 in Free-Fly**, and `+y` had +0.00 and +0.86. That was the
"free-fly tilts the view axis" report.

Four places had the axis hard-coded and now read `FLY_UP`: the camera's own `up`,
`_quat_from_forward`'s level-horizon reference, `_move_basis`'s basis, and (via
`self.up`) vispy's auto-roll, which is switched off anyway. One constant, and
the two modes cannot disagree without the constant being changed once.

`FLY_EAST` is any direction perpendicular to it — the zero of yaw. Which
direction it is only fixes where yaw reads zero, and the angles are re-anchored
on every press, so it is not observable; but it is written down rather than
picked out of the air.

### Free-fly look: pixels, incrementally, and clamped

Holding the left button steers. The view follows the mouse one
`LOOK_DEG_PER_PX` per pixel and stays where it is on release — a flight-sim
mouse-stick, not a rubber band back to the point you pressed. Three properties,
each of which was wrong before, and each with the measurement that caught it:

- **The delta is in screen pixels.** `SceneMouseEvent.pos` is the mouse mapped
  through the *camera's* transform, so it is a scene-space point whose size
  depends on where the camera looks and how far away the scene is. Differencing
  it turned a **zero-pixel** move into a **118-degree** swing, and 40 pixels of
  real travel into 61 degrees back the other way — changing again once the
  camera had flown somewhere. `event.mouse_event.pos` is the raw pixel.
- **The angles are re-anchored on every press**, not carried between drags. They
  are a parameterisation, so anything that turned the view in between — entering
  Free-Fly, a view-snap, the camera's own look keys — is picked up by the next
  press instead of being snapped back by the first mouse move.
- **The direction each mouse axis turns is measured, not remembered.** The look
  is a `(yaw, pitch)` accumulator, so the sign that turns "drag right" into "look
  right" falls out of the *handedness* of the parameterisation, which falls out
  of which axis is up. That is a trap rather than a fact: with the horizon at
  `+y` the yaw had to be applied backwards, and moving it to `+z` — the fix
  above — silently inverted the look instead of leaving it alone. So
  `_calibrate_look` perturbs each angle on every press and keeps the sign that
  moves the forward toward the camera's own screen-right (yaw) and screen-up
  (pitch). The pitch is then applied negated, because screen y grows downward.
  Verified by flipping `FLY_UP` to `+y` again: the look still reads correctly on
  both axes, which is the whole point of deriving it.
- **The pitch is clamped to `MAX_ELEVATION_DEG`.** The pitch axis of a
  world-up convention is `fwd x world-up`, which is undefined when the view *is*
  world-up. Clamping the *angle* keeps the singularity out of reach: at the limit
  the view simply stops. Clamping the geometry afterwards — rotating back by the
  overshoot — does not work, and the reason is worth recording: the axis is
  still nearly degenerate at 89°, so the next step became a roll and the view
  bounced between −89 and −81 degrees forever.

`_quat_from_forward` is the one forward-to-quaternion mapping, and the reason
the look goes through it. A near-identical twin, `_quat_from_axes`, took the
axes as arguments and stacked them as *columns* with no determinant guard; it
did not produce the forward it was given — asking for `(0.819, 0.506, -0.269)`
came out as `(-0.041, -0.363, 0.931)`, **a 118-degree error**. That number *is*
the zero-pixel jump above, so the whole of the harsh jumping was one helper.
`_quat_from_forward` rows the axes, flips `r` when the determinant goes
negative, and is the path that has always looked right (entering Free-Fly).

### The free-fly hint

A small overlay, bottom-left, shown only while Free-Fly is live, reading
`FLY_HINT_TEXT`. Free-Fly is a mode you can get *stuck* in — the cursor is
free, so nothing on screen says you are flying except this — and the way out is
a key, so the key has to be on screen.

Bottom-left is the only corner no overlay is in: the bar owns the whole top, the
rule bar the bottom centre, the inspector the bottom right. It shares the grid
cell rather than taking a row, because a row would resize the canvas, and
resizing the canvas moves the camera — the hint would jolt the view on the way
in. It is mouse-transparent, like the inspector: an overlay that eats clicks is
worse than the confusion it prevents.

### Overlays in one cell stack by the order they were added

The bar, the hint, the rule bar and the inspector all share that one cell, so
they overlap and Qt stacks them by `addWidget` order. The rule bar is added
last, which put it **on top of the inspector**: the two only meet once the
window is narrow (a fixed 620px rule bar centred against a 320px inspector on
the right, so they overlap below roughly 1150px of width), and there the rule
bar won and took the inspector with it. `self.insp.raise_()` fixes it, and it
is the same idiom a popover already uses in `_show_popover`. Asserted as a
pair, because either half alone is vacuous: that the two geometries really
intersect, and that the inspector is later in the parent's child list.

Stacking order is not readable from `childAt()`: it returns the first match
rather than the topmost, which is the opposite of what the name suggests. The
parent's `children()` order does follow `raise_()`, so that is the probe.

### The inspector shows the same thing in every view mode

It did not, and that is a rule now rather than an accident. The payload used to
branch: the intrinsic Moment-Fibre view got the exact fibre and the moments,
every other view a cheaper form whose y carried an omega offset instead. Two
reasons that was wrong — the moment lines describe the *point*, not the
projection, so they belong to whichever view you happen to be in; and a readout
that changes with the view mode is a readout you have to re-learn, the same `n`
in a different format depending on a control. The payload is now built once,
with no branch, and the factors appear exactly once, as `fibre F(n)`, rather
than twice in two encodings.

M3 was removed with it. It was never an axis of any view, so the "retained"
line in the inspector was a moment nothing read, displayed under a label
explaining that nothing read it. Carrying a quantity the view does not use is
the same mistake as the √K toggle above: it costs work on every hover and
invites a reader to believe it matters.

### Enforced by tests

`--uitest` (109 checks) holds, for this section:


- a 0-pixel move with the button held turns the view by **nothing**;
- 40 pixels turns the view by exactly `LOOK_DEG_PER_PX * 40`;
- the same 40 pixels turns the view identically as 1, 4 or 8 move events — the
  look is a rate, not a per-event step;
- free-fly's up axis is the axis Regular mode renders up, asserted as *the same
  axis* rather than a hard-coded vector;
- the look turns **the way the drag reads**, resolved in the screen frame:
  dragging right moves the forward toward the camera's own screen-right, and
  dragging up toward its screen-up. A total of N degrees reads the same whether
  the view turned left or right, so the magnitude checks cannot see an inverted
  look at all — this is the check that can;
- unbounded pitch travel parks the view exactly **on** `MAX_ELEVATION_DEG`, read
  along `FLY_UP` (not merely inside a bound: 1000 degrees wraps anywhere);
- a view aimed from outside a drag survives a subsequent 0-pixel drag, so the
  re-anchoring works;
- the hint is hidden in Regular, shown in Free-Fly, carries `FLY_HINT_TEXT`, is
  mouse-transparent, and overlaps neither the rule bar nor the inspector;
- `F11` enters and `ESC` leaves, switching camera, label, check state and hint
  together, through a **real** key event on the canvas;
- each mode's help names the keys that work *in that mode* — `F11` in both,
  `ESC` in Free-Fly only, because `ESC` does not leave Regular mode;
- the canvas carries **no vispy key bindings** (`_keys_check` empty), which is
  the only headless-observable form of "F11 does not go fullscreen";
- every pan key moves the camera, each arrow equals its letter, and the platform's
  upper-case letter key still pans.

Sixteen mutations, each caught by a named check: restoring `keys="interactive"`,
disabling the F11 branch, never showing the hint, removing the pitch clamp,
removing the re-anchor, re-differencing scene-space `pos`, anchoring the delta
at the press, re-adding the arrow aliases, putting the fly camera's up back to
`+y`, inverting the yaw sign, inverting the pitch sign, and leaving the
calibration un-restored (which nudges the view by a fraction of a degree on
every bare click), removing the case normalisation (all four letters die),
dropping the arrows again, giving an arrow a flipped sign, and making the check
fake a lower-case key again so the platform's real one goes untested.

Two things here are **not** asserted, and the record says so rather than
implying coverage: that `F11` does not toggle fullscreen and that `ESC` does not
close the window are window-manager behaviours the offscreen platform silently
ignores, so only the binding list is checked; and the pitch *direction* (drag up
pitches up) cannot be asserted headlessly, so it is specified here.
