# Engine tasks

Planned work, in phases. Each phase is independently shippable and ends with both
suites green. Nothing here is built; this file records the order and the reason.

Scope: `engine/`. The dataset schema is a separate question, tracked in
`DATASET_SCHEMA_DRAFT.md`.

## The four ideas

1. **Dynamic dataset expansion** — a user drops in a CSV of extra fields keyed by
   `n`, and those columns become searchable.
2. **A named filter registry** — reusable filters as names: `squarefree` expands to
   an expression, so a rule reads `squarefree and n % 3 == 0`.
3. **Two searches** — one narrows the visible set, one highlights within it.
4. **A straighter UI** — fewer controls, because the search language already
   expresses what the controls duplicate.

Order: 2 → 1 → 3 → 4. The registry is pure addition and unlocks the rest; the UI
reduction comes last so nothing is removed before a replacement exists.

## What already exists

Established by reading the code, not assumed:

| need | already there | where |
| --- | --- | --- |
| append rows + recompute metrics | `add_dataset(name, values)` | `filter_engine.py:425` |
| register a set without appending rows | `carry_series(name, values)` | `filter_engine.py:437` |
| a set as a rule-language callable | `in_series('name')` | `filter_engine.py:1169` |
| one composed expression for all filtering | `focus_expression()` | `filter_engine.py:713` |
| the mask every consumer uses | `focus_mask()` | `filter_engine.py:793` |
| expression caching, invalidated by epoch | `(text, self._rule_epoch)` | `filter_engine.py:1196` |
| AST-level rewrite, not string substitution | `_transform(tree)` | `filter_engine.py:920` |
| a second *visual* layer | `backdrop_layer` | `vispy_canvas.py:920` |
| on-demand metrics for rows not in the file | `metrics_for(values)` | `metrics.py` |

Two of these are closer to the target than they look. `focus_expression()` already
returns the whole filter state as one readable string, so a filter is fully
expressible as text today. And `in_series` already *is* a tagged custom field —
a series is a one-column dataset with a name.

## Phase 1 — Named filter registry

Macros for the rule language. Ships alone; changes no existing behaviour.

1. **Call syntax.** A macro is written with parentheses: `prime()`,
   `semiprime()`. The parentheses are the signal, and they cost nothing: the
   evaluator already parses `prime()` today and returns `None` for it, so the
   call namespace is entirely unoccupied. A bare `prime` is a column reference
   and stays one.
2. **Store.** A registry of `name -> expression`, persisted as text beside
   `series/`. Ship with defaults the engine already agrees with — each one
   checked against the class it replaces, on the 100k carrier:

   | macro | body | rows | equalled the engine class |
   | --- | --- | --- | --- |
   | `prime()` | `K == 0` | 9,592 | `Primes`, exactly |
   | `prime_power()` | `omega == 1 and K != 0` | 108 | `Prime Powers`, exactly |
   | `semiprime()` | `Omega == 2` | 23,378 | `Semiprimes`, exactly |
   | `squarefree()` | `omega == Omega` | 60,793 | the flag, not the class — see below |
   | `perfect()` | `sigma == 2 * n` | 4 | `Perfect Numbers`, exactly |
   | `abundant()` | `sigma > 2 * n` | 24,795 | `Abundant Numbers`, exactly |
   | `deficient()` | `sigma < 2 * n` | 75,200 | `Deficient Numbers`, exactly |
   | `general_composite()` | `K != 0` | 90,407 | `General Composites`, exactly |

   The three abundance macros are relations on `sigma`, not reads of
   `is_perfect` and friends. The relation is the claim; the column is one
   spelling of it. `squarefree()` returns the whole squarefree set, 60,793
   rows, while the engine's *Square-free Composites* class is 51,201. Both are
   correct; they answer different questions, and the macro is the more
   fundamental one. There is no `squarefree_composite()`:
   `squarefree() and not prime()` says it in one line, and a named filter for
   it would be a checkbox with extra syntax.
3. **Expand at the AST, not the string.** Expand the call into the parsed tree
   of its body, so `squarefree() and n % 3 == 0` gets precedence right for
   free. `_transform` already rewrites nodes in place.
4. **No nesting.** A macro body may not call another macro. Not enforced by
   refusing — simply not offered. Deferred; see the idea pool.
5. **One forbidden-name list.** A macro name may not collide with a column, a
   class identifier, or a function the language already provides. The functions
   are a short, fixed set: `isin`, `in_series`, `in_fibre`, `in_fiber`,
   `rank_in`, `local_max`, `local_min`, `next_gap`, and the builtins `len`,
   `abs`, `min`, `max`, `sum`, `float`, `int`. One list, checked on registration.
6. **Expose to the namespace.** So `help`, `rule_visible_names` and the rule
   editor's completion all see macros the way they see classes today.
7. **Document them in the help screen.** They belong in `LANGUAGE_NOTES`, beside
   the existing warnings, with their expansions shown.
8. **Bump the epoch when the registry changes**, so a redefinition cannot be
   served from `_expr_cache`.

Decided:

- No nested macros, from day one. Deferred, not forbidden.
- No shadowing. One forbidden-name list, covering columns, classes and
  functions.

Open only on ordering: whether macro names live in the help screen's function
table (alongside `isin`) or in their own section beside `LANGUAGE_NOTES`.

### Idea pool

Deferred deliberately, recorded so they are not relitigated:

- **Nested macros.** `squarefree()` calling another macro. Safe once a cycle
  guard exists, but it makes expansion order part of the contract.
- **Parameterised macros** — `divides(3)`, `is_between(100, 200)`. Genuinely
  useful and a much larger job than a fixed registry: the body is no longer a
  constant, so it has to be a function evaluated per row rather than a mask
  computed once.
- **Macro shadowing a column**, if it is ever wanted, as an explicit opt-in
  rather than a default.

## Phase 2 — Dynamic dataset expansion

User-supplied columns, searchable. The series case becomes a special case of this.

1. **Load and align.** Read a CSV keyed by `n`, align it onto the carrier, and
   inject each column into the rule namespace under its own name.
2. **Clip to the carrier.** A user dataset naming integers outside `2..N` is
   clipped to the carrier, and the dialog says how many were dropped. Clipping is
   enough for now; `carry_series`'s docstring records what extending cost once —
   re-materialising carried members left 20666 rows where the 1k carrier has 999,
   with the previous dataset still on screen. Extending, or asking per load, is
   deferred to the idea pool.
3. **Name collisions are refused, at load.** A custom column may be named `n` or
   nothing else: no default-dataset column, no class identifier, no rule
   function, no macro. The same forbidden-name list as phase 1, reused. A
   collision is a load-time error naming both sides, never a silent override.
4. **Missing keys are not zero.** A field absent for some `n` must be *missing*,
   not `False`. A silent `False` reads as "the filter found nothing" instead of
   "the data is not there".
5. **Persist like a series.** Same store shape, so a user dataset reloads on
   launch and round-trips through a session.
6. **Reuse the loader's alias resolution**, so a user CSV may spell a column the
   way the engine already accepts.

Decided: clip to the carrier; refuse name collisions.

### Idea pool

- **Extending the carrier** rather than clipping, or asking per load. Clipping is
  enough for now; the failure that motivates the alternative is recorded in
  `carry_series`.
- **A user dataset that replaces the carrier** rather than extending it.

## Phase 3 — Two searches

One filter, one highlight. The visual half existed; the second mask did not.

1. **One field, two wrappers.** `filter(X)` reduces the available points and
   `highlight(X)` marks points inside that reduced set. The split is at the top
   level only, and a bare term is a filter term, so every rule that predates the
   wrappers keeps filtering unchanged. Done.
2. **`highlight_expression()` and `highlight_mask()`.** `None` when no highlight
   was asked for, which is not the same as an empty one. The mask is intersected
   with the focus **in the engine**, so "a highlight can never reach an excluded
   point" holds by construction. Done.
3. **Three populations, and the excluded set is never drawn.** `focus`,
   `focus & highlight`, `focus & ~highlight`. `~focus` is not drawn in either
   mode. Done.
4. **Two ways to show the highlight.** `Focus`: the reduced set drawn normally,
   the highlighted points near-white. `Context`: the reduced set faint, the
   highlighted points shining over it. The backdrop is the reduced set *minus*
   the marked points — never its complement. That is why the old toggle could
   not simply be re-labelled: it used to draw what the filter had **rejected**,
   so the faint layer grew as the filter narrowed. The toggle is now a
   highlighting mode and nothing else; what is selected comes from the field.
   Done.
5. **Refuse what has no reading.** `or` across the two searches (both sides are
   filters; nothing says which set the union belongs to), a wrapper inside a
   wrapper, a wrapper with other than one argument. Each with its reason in the
   status line rather than a silent guess. Done.

Parked: `rank_in`, `local_max`, `local_min`, `next_gap`. Unused so far, so the
question of what they compare against once there are two searches is deferred
rather than answered; the functions stay and their semantics are untouched.

## Phase 4 — Straighter UI

The reduction. **Done** — 6ebc1e2 and 749e6de.

Every removed control, against the expression that reproduces it, all checked on
the 100k carrier:

| removed | reproduces it | rows, both ways |
| --- | --- | --- |
| Classes, 15 checkboxes | `prime()`, `semiprime()`, `squarefree()`, … | 8 of 15 exactly; the other 7 are one line of rule |
| Omega Layers | `Omega in {2, 3}` | same mask |
| omega Sub-layers | `omega in {1, 4, 5}` | same mask |
| Divisibility `n = a (mod m)` | `n % 4 == 1` | same mask |
| Divisibility `d \| n` | `n % 13 == 0` | same mask |

So the inventory found no capability the language lacked, which is why nothing
had to be built before anything could be removed. The bar keeps two popovers.

The `Filter` / `Highlight` toggle went in phase 3, replaced by Focus / Context.

Still open in this phase: a dataset picker for user-defined datasets, and a
filter list for the registry. The snap cluster and the rule field's validity
reporting stay; both earn their place, see `UI_RULES.md`.

## Risks

| risk | mitigation |
| --- | --- |
| A user column shadows a canonical one | refused at load, naming both sides (phase 2, step 3) |
| A missing key reads as `False` | missing stays missing (phase 2, step 4) |
| Clipping silently loses rows | the dialog reports how many were dropped |
| A macro name shadows a column or function | refused at registration, from one list (phase 1, step 5) |
| UI reduced before replacements exist | phase 4 is last and gated on 1–3 |
| Two searches blur into one purpose | stated at the top of phase 3: filter decides what exists, highlight decides what is marked |
| A rejected rule blanks the view | the engine keeps the last good *rule*, not just the last good focus; `uitest_rulefield.py` holds it |

## Known

- A `GL_INVALID_VALUE` on draw during `uitest_popover`, once per run. It is
  **pre-existing**: it reproduces on `vispy_canvas.py` as committed in `4a066ac`,
  with none of this work applied. Not diagnosed.

## Out of scope

The dataset schema itself — which fields the default datasets carry — is a
separate question in `DATASET_SCHEMA_DRAFT.md`. The idea that a numeric field
should be dropped when the language can derive it (`is_squarefree` from
`omega == Omega`) belongs there, not here.
