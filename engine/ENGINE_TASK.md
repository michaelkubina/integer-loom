# Engine tasks

Open work, and why it is ordered this way. Scope: `engine/`. The dataset schema is a
separate question, tracked in `DATASET_SCHEMA_DRAFT.md`.

Line numbers are verified against `8922021`; re-check them when editing this file.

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

**Shipped, not repeated here.** The bar's store-a-filter affordance. Two searches in one
field. The reduction from six popovers to two. The eight macro bodies and why each is spelled the way it is, including the two
that were tried and are wrong, are in the comment above `DEFAULT_MACROS`. The removed
controls and the rule that reproduces each are in the message of `6ebc1e2`.

## 1. Macro registry — shipped

The store is `macros/macros.json`, and `filter_engine.py` holds no preset table.
`kind` is the whole immutability rule: a `default` is the engine's, fixed in both
name and body; a `custom` is yours. To disagree with `prime()`, store
`my_prime()`.

Redefining a default is refused, not merely discouraged: the redefinition would
keep the name, and `remove_macro` refuses on the name, so the engine would call
it protected while it is not.

The shipped bodies, and the two that are wrong and must not be re-adopted. Each
was measured on the 100k carrier against the loader flag it reproduces — two
independent derivations of one claim, not a macro and a mask from one table:

| macro | body | rows | reproduces |
| --- | --- | --- | --- |
| `prime()` | `K == 0` | 9,592 | `is_prime`, exactly |
| `prime_power()` | `omega == 1 and K != 0` | 108 | `~is_prime & is_prime_power`, exactly |
| `semiprime()` | `Omega == 2` | 23,378 | `is_semiprime`, exactly |
| `squarefree()` | `omega == Omega` | 60,793 | `is_squarefree`, exactly |
| `perfect()` | `sigma == 2 * n` | 4 | `is_perfect`, exactly |
| `abundant()` | `sigma > 2 * n` | 24,795 | `is_abundant`, exactly |
| `deficient()` | `sigma < 2 * n` | 75,200 | `is_deficient`, exactly |
| `general_composite()` | `K != 0` | 90,407 | `~is_prime & n > 1`, exactly |

The three abundance macros are relations on `sigma`, not reads of the flag
columns. The relation is the claim; the column is one spelling of it.

Two bodies that were tried and are wrong:

- `'Omega == 2 and omega == 2'` for `semiprime` — `omega == 2` demands two
  DISTINCT primes, so it drops the 65 prime squares (4, 9, 25, …).
- `'omega == 1 and not prime()'` for `prime_power` — the same 65, the other
  spelling. `K != 0` is the negation of the definition.

`squarefree()` is the flag, primes included. There is no `squarefree_composite()`:
`squarefree() and not prime()` says it in one line, and a named filter for it would
be a checkbox with extra syntax.

Chaining is refused at registration, and the refusal names the callee. It used to
register and then evaluate to `None`, indistinguishable from a typo of the macro
name — and the status line said only "invalid rule".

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
  Costs 102px of the 556px rule field; `rule_help` lists all eight, and `prime()` is
  seven characters, so it is not yet worth it.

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
| An engine macro is redefined, renamed or removed | refused by `kind`; disagreeing with one means storing another name |
| A macro body names something unknown, or chains | refused at registration, naming the callee |
| A save alters an engine macro | `save()` writes defaults from the engine's table, never from the file |
| A macro rejected by `define_macro` raises out of a Qt slot | `_on_store_macro` catches it and puts the reason in the status line |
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