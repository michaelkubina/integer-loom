# Engine tasks

Open work, and why it is ordered this way. Scope: `engine/`. The dataset schema is a
separate question, tracked in `DATASET_SCHEMA_DRAFT.md`.

Line numbers are verified against `5ee7bd5`; re-check them when editing this file.

## What already exists

Read off the code, not assumed:

| need | already there | where |
| --- | --- | --- |
| append rows + recompute metrics | `add_dataset(name, values)` | `filter_engine.py:401` |
| register a set without appending rows | `carry_series(name, values)` | `filter_engine.py:413` |
| a set as a rule-language callable | `in_series('name')` | `filter_engine.py:1367` |
| one composed expression for all filtering | `focus_expression()` | `filter_engine.py:936` |
| the mask every consumer uses | `focus_mask()` | `filter_engine.py:996` |
| two searches out of one field | `split_rule_text()`, `highlight_mask()` | `filter_engine.py:742`, `:808` |
| expression caching, invalidated by epoch | `key = (text, self._rule_epoch)` | `filter_engine.py:1393` |
| AST-level rewrite, not string substitution | `_transform(tree)` | `filter_engine.py:1094` |
| a second *visual* layer | `backdrop_layer` | `vispy_canvas.py:616` |
| on-demand metrics for rows not in the file | `metrics_for(values)` | `metrics.py:56` |
| name -> expression store, on disk | `macro_store.load()`, `macro_store.save()` | `macro_store.py:38`, `:85` |
| the registry API over it | `define_macro`, `remove_macro`, `macro_names` | `filter_engine.py:868` |
| a body naming something unknown | `unknown_calls(body)` | `filter_engine.py:841` |
| the forbidden-name list | `reserved_rule_names()` | `filter_engine.py:828` |
| a user dataset, read and described | `load_userdata()`, `list_userdata()` | `dataset_loader.py:348`, `:308` |
| a user dataset, applied to the carrier | `set_user_columns()`, `_realign_user_columns()` | `filter_engine.py:636`, `:677` |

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

## 2. Dynamic dataset expansion — done

`engine/userdata/`, `dataset_loader.load_userdata()`, a section in the Data popover.

A user dataset is `n` plus one or more fields, keyed by `n`, and never a carrier.
Alignment is a **lookup, not an append**: an `n` the carrier does not carry is left
out and counted, never materialised through `metrics_for`, because computing K(n)
for a ten-digit integer is expensive and the user asked for a filter column, not
for new points.

Three shapes, disjoint by construction rather than by a name check:

| written | means |
| --- | --- |
| `delta` | a user field, or a canonical column |
| `delta()` | a macro |
| `in_series('delta')` | a series |

The bare-name series injection was the one thing breaking this: a series and a
field of the same name were both reachable, and which one answered was decided by
injection order. Deleted. `(delta)` was considered for the series and is
impossible — Python's parser discards grouping parens, so `delta` and `(delta)`
are the same tree.

Missing stays missing. A `np.ma.MaskedArray`, not `NaN`: `NaN` compares `False`
under `>` but `True` under `!=`, so a negated rule would select every row that has
no data. All of int, float, bool, string and ISO dates work, and a bare text
column is correctly not a predicate.

Refused at load, each naming its reason: no `n`; no field beyond it; a duplicate
`n`; a field name already a column, a function or another dataset's field.
`reserved_rule_names()` already covers all of them, because it includes the rule
namespace and the namespace carries the user columns.

Carrier changes re-align and **report** what was dropped. The bug that made this
engine-only: `_append_rows` loops over the keys `metrics_for` returned, so a user
column kept the old length while `n` grew, and every rule naming it compared
mismatched arrays and answered `None` — which reads as "invalid rule".

## 3. Editing a custom macro, and a combo box

- **Editing a custom macro.** The bar creates; it does not edit. `save()` writes by
  name, so redefine, rename and delete are one call each, and today the route is the
  file. A dialog is wanted only if editing by hand proves tedious.
- **A combo box beside the store button** to insert `name()` rather than type it.
  Costs 102px of the 426px rule field; `rule_help` lists them all, and `prime()` is
  seven characters, so it is not yet worth it.

The snap cluster and the rule field's validity reporting stay; both earn their place,
see `UI_RULES.md`.

The snap cluster and the rule field's validity reporting stay; both earn their place,
see `UI_RULES.md`.

## Decisions

Not to be relitigated without a reason:

- No chained macros. Refused at registration, naming the callee.
- No shadowing. One forbidden-name list, covering columns, functions and user fields.
- Clip to the carrier rather than extending it.
- Refuse name collisions rather than resolving them.
- Align a user dataset by lookup, never by appending rows.
- Empty rule means no filter, not an empty selection.

## Idea pool

- **Parameterised macros** — `divides(3)`, `is_between(100, 200)`. Much larger than a
  fixed registry: the body is no longer a constant, so it must be a function evaluated
  per row rather than a mask computed once.
- **Extending the carrier** rather than clipping, or asking per load. Clipping is enough
  for now.
- **`rank_in`, `local_max`, `local_min`, `next_gap`** are parked in the namespace and
  unused. What they compare against now that there are two searches is unanswered; their
  semantics are untouched.

## Risks

| risk | mitigation |
| --- | --- |
| A macro name shadows a column or function | refused at registration, from one list |
| An engine macro is redefined, renamed or removed | refused by `kind`; disagreeing with one means storing another name |
| A macro body names something unknown, or chains | refused at registration, naming the callee |
| A save alters an engine macro | `save()` writes defaults from the engine's table, never from the file |
| A macro rejected by `define_macro` raises out of a Qt slot | `_on_store_macro` catches it and puts the reason in the status line |
| An absent user value reads as `False` | a mask, filled `False` only at the last step, so `!=` cannot select a row with no data |
| A user column keeps the old length after an append | `_realign_user_columns()` runs on every carrier change |
| An `n` the carrier lacks is dropped silently | the count is reported when the dataset is applied |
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