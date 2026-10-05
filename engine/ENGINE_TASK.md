# Engine tasks

Open work, and why it is ordered this way. Scope: `engine/`. The dataset schema is a
separate question, tracked in `DATASET_SCHEMA_DRAFT.md`.

Line numbers are verified against `8922021`; re-check them when editing this file.

## What already exists

Read off the code, not assumed:

| need | already there | where |
| --- | --- | --- |
| append rows + recompute metrics | `add_dataset(name, values)` | `filter_engine.py:420` |
| register a set without appending rows | `carry_series(name, values)` | `filter_engine.py:432` |
| a set as a rule-language callable | `in_series('name')` | `filter_engine.py:1267` |
| one composed expression for all filtering | `focus_expression()` | `filter_engine.py:836` |
| the mask every consumer uses | `focus_mask()` | `filter_engine.py:896` |
| two searches out of one field | `split_rule_text()`, `highlight_mask()` | `filter_engine.py:692`, `:758` |
| expression caching, invalidated by epoch | `key = (text, self._rule_epoch)` | `filter_engine.py:1294` |
| AST-level rewrite, not string substitution | `_transform(tree)` | `filter_engine.py:994` |
| a second *visual* layer | `backdrop_layer` | `vispy_canvas.py:616` |
| on-demand metrics for rows not in the file | `metrics_for(values)` | `metrics.py:56` |
| name -> expression store, in memory | `define_macro`, `remove_macro`, `macro_names` | `filter_engine.py:788` |
| the forbidden-name list | `reserved_rule_names()` | `filter_engine.py:778` |

Two of these are closer to the target than they look. `focus_expression()` returns the
whole filter state as one readable string, and `in_series` already *is* a tagged custom
field — a series is a one-column dataset with a name.

**Shipped, not repeated here.** The named-filter registry and its eight defaults, with
the measured row counts; two searches in one field; the reduction from six popovers to
two. The eight macro bodies and why each is spelled the way it is, including the two
that were tried and are wrong, are in the comment above `DEFAULT_MACROS`. The removed
controls and the rule that reproduces each are in the message of `6ebc1e2`.

## 1. Macro persistence

**The gap.** `self.macros = dict(DEFAULT_MACROS)` (`filter_engine.py:329`) is
per-process, so a user-defined macro dies with the window. There is no UI: nothing
calls `define_macro`, so a macro can only be created from a REPL. Until both exist this
is a fixed table with a programmatic door, not a registry.

- **Persist as text beside `series/`.** Copy the shape in `series_store.py`: one file
  per entry, a manifest for the catalogue, `load()` at startup beside `series_store.load`.
  Store the *body*, so a redefinition is a file edit and defaults are not rewritten.
- **A dialog to create, redefine and remove.** Name, body, and the current list. It must
  surface `define_macro`'s `ValueError` as a message — the reserved-name refusal and
  the non-expression refusal are the whole point of them, and an exception crossing a
  Qt slot loses them.
- **Decide whether `rule_namespace()` should carry macros.** It does not today, and does
  not need to: expansion happens in `_transform` at `filter_engine.py:1047`, so the
  namespace never sees the name. That is a deliberate split worth stating rather than
  re-deriving — but confirm it is the intended one, because the phase-1 plan said macros
  should be in the namespace and they are not.

Persistence before the dialog, or the dialog has nothing to persist.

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

## 3. A dataset picker and a filter list

Both blocked on the two above: a picker over datasets that cannot be loaded, and a filter
list over a registry with nothing user-created in it.

- **Dataset picker.** `probe()` (`dataset_loader.py:248`) and `list_datasets()` (`:289`)
  exist and are unused by the window. They return `{name, rows, ok, missing}`, so the
  picker can say "this file is not a dataset" instead of failing five seconds in.
- **Filter list.** The macros, with bodies, and the way to edit each.

The snap cluster and the rule field's validity reporting stay; both earn their place,
see `UI_RULES.md`.

## Decisions

Not to be relitigated without a reason:

- No nested macros. Deferred, not forbidden.
- No shadowing. One forbidden-name list, covering columns and functions.
- Clip to the carrier rather than extending it.
- Refuse name collisions rather than resolving them.

## Idea pool

- **Nested macros.** `squarefree()` calling another macro. Safe once a cycle guard exists,
  but it makes expansion order part of the contract.
- **Parameterised macros** — `divides(3)`, `is_between(100, 200)`. Much larger than a
  fixed registry: the body is no longer a constant, so it must be a function evaluated
  per row rather than a mask computed once.
- **Macro shadowing a column**, as an explicit opt-in, if it is ever wanted.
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
| A macro rejected by `define_macro` raises out of a Qt slot | the dialog catches it and shows the message |
| Two searches blur into one purpose | stated at the top of `ENGINE_TASK.md` history: filter decides what exists, highlight decides what is marked |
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