# Engine tasks

Open work, and why it is ordered this way. Scope: `engine/`. The dataset schema is a
separate question, tracked in `DATASET_SCHEMA_DRAFT.md`.

Line numbers are verified against `5ee7bd5`; re-check them when editing this file.

## What already exists

Read off the code, not assumed:

| need | already there | where |
| --- | --- | --- |
| append rows + recompute metrics | `add_dataset(name, values)` | `filter_engine.py:384` |
| register a set without appending rows | `carry_series(name, values)` | `filter_engine.py:396` |
| a set as a rule-language callable | `in_series('name')` | `filter_engine.py:1281` |
| one composed expression for all filtering | `focus_expression()` | `filter_engine.py:850` |
| the mask every consumer uses | `focus_mask()` | `filter_engine.py:910` |
| two searches out of one field | `split_rule_text()`, `highlight_mask()` | `filter_engine.py:656`, `:722` |
| expression caching, invalidated by epoch | `key = (text, self._rule_epoch)` | `filter_engine.py:1308` |
| AST-level rewrite, not string substitution | `_transform(tree)` | `filter_engine.py:1008` |
| a second *visual* layer | `backdrop_layer` | `vispy_canvas.py:616` |
| on-demand metrics for rows not in the file | `metrics_for(values)` | `metrics.py:56` |
| name -> expression store, on disk | `macro_store.load()`, `macro_store.save()` | `macro_store.py:38`, `:85` |
| the registry API over it | `define_macro`, `remove_macro`, `macro_names` | `filter_engine.py:782` |
| a body naming something unknown | `unknown_calls(body)` | `filter_engine.py:755` |
| the forbidden-name list | `reserved_rule_names()` | `filter_engine.py:742` |

Two of these are closer to the target than they look. `focus_expression()` returns the
whole filter state as one readable string, and `in_series` already *is* a tagged custom
field — a series is a one-column dataset with a name.

**Shipped.** Two searches in one field. The reduction from six popovers to two. The
macro store. The removed controls and the rule that reproduces each are in the message
of `6ebc1e2`.

## 1. Macro registry — done

`macros/macros.json`, `macro_store.py`. A `default` is the engine's, refused on
redefine and on remove; a `custom` is yours. Each body is checked against the loader
flag it reproduces by `selftest.py`.

## 2. Dynamic dataset expansion

User-supplied columns keyed by `n`, searchable. A series becomes a special case.
Untouched: `load_dataset` (`dataset_loader.py:85`) reads one fixed schema through
`COLUMN_ALIASES` (`:18`), and no user CSV can reach it.

- **Load and align.** Read a CSV keyed by `n`, align onto the carrier, inject each
  column into the rule namespace under its own name.
- **Clip to the carrier.** A user dataset naming integers outside `2..N` is clipped, and
  the dialog says how many were dropped. `carry_series`'s docstring records what
  extending cost once — re-materialising carried members left 20666 rows where the 1k
  carrier has 999, with the previous dataset still on screen.
- **Name collisions are refused, at load.** No default column, no rule function, no
  macro. `reserved_rule_names()` already exists and already covers all three; reuse it
  rather than writing a second list. A collision is a load-time error naming both sides,
  never a silent override.
- **Missing keys are not zero.** A field absent for some `n` must be *missing*, not
  `False`. A silent `False` reads as "the filter found nothing" instead of "the data is
  not there", and no check can tell those apart afterwards.
- **Persist like a series.** Same store shape, so it reloads on launch and round-trips
  through a session.
- **Reuse the loader's alias resolution**, so a user CSV may spell a column the way the
  engine already accepts. `probe()` already does this at `dataset_loader.py:275`.

Steps 3 and 4 are correctness work with no UI at all, and can land engine-only.

## 3. A dataset picker, and editing a custom macro

- **A dataset picker.** `probe()` (`dataset_loader.py:248`) and `list_datasets()`
  (`:289`) exist and are unused by the window. They return `{name, rows, ok, missing}`,
  so the picker can say "this file is not a dataset" instead of failing five seconds in.
- **Editing a custom macro.** The bar creates; it does not edit. A store already
  supports it — `save()` writes by name, so redefine, rename and delete are one call
  each — and today the route is the file. A dialog is wanted only if editing by hand
  proves tedious.
- **A combo box beside the store button** to insert `name()` rather than type it.
  Costs 102px of the 426px rule field; `rule_help` lists them all, and `prime()` is
  seven characters, so it is not yet worth it.

The snap cluster and the rule field's validity reporting stay; both earn their place,
see `UI_RULES.md`.

## Decisions

Not to be relitigated without a reason:

- No chained macros. Refused at registration, naming the callee.
- No shadowing. One forbidden-name list, covering columns and functions.
- Clip to the carrier rather than extending it.
- Refuse name collisions rather than resolving them.

## Idea pool

- **Parameterised macros** — `divides(3)`, `is_between(100, 200)`. Much larger than a
  fixed registry: the body is no longer a constant, so it must be a function evaluated
  per row rather than a mask computed once.
- **Extending the carrier** rather than clipping, or asking per load. Clipping is enough
  for now.
- **A user dataset that replaces the carrier** rather than extending it.
- **`rank_in`, `local_max`, `local_min`, `next_gap`** are parked in the namespace and
  unused. What they compare against now that there are two searches is unanswered; their
  semantics are untouched.

## Risks

| risk | mitigation |
| --- | --- |
| A user column shadows a canonical one | refused at load, naming both sides, from the existing list |
| A missing key reads as `False` | missing stays missing (task 2) |
| Clipping silently loses rows | the dialog reports how many were dropped |
| A macro name shadows a column or function | refused at registration, from one list |
| An engine macro is redefined, renamed or removed | refused by `kind`; disagreeing with one means storing another name |
| A macro body names something unknown, or chains | refused at registration, naming the callee |
| A save alters an engine macro | `save()` writes defaults from the engine's table, never from the file |
| A macro rejected by `define_macro` raises out of a Qt slot | `_on_store_macro` catches it and puts the reason in the status line |
| Two searches blur into one purpose | `filter()` decides what exists, `highlight()` decides what is marked; `UI_RULES.md` |
| A rejected rule blanks the view | the engine keeps the last good *rule*, not just the last good focus; `uitest_rulefield.py` holds it |

## Known

- A `GL_INVALID_VALUE` on draw during `uitest_popover`, once per run. It is
  **pre-existing**: it reproduces on `vispy_canvas.py` as committed in `4a066ac`, with
  none of this work applied. Not diagnosed.

## Out of scope

The dataset schema itself — which fields the default datasets carry — is a separate
question in `DATASET_SCHEMA_DRAFT.md`. The idea that a numeric field should be dropped
when the language can derive it (`is_squarefree` from `omega == Omega`) belongs there,
not here.