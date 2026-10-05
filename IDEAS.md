# Ideas

Considered, not scheduled. An idea moves here once it is understood well enough
to be written down and not yet wanted.

Open work is [`engine/ENGINE_TASK.md`](engine/ENGINE_TASK.md).

## Parameterised macros

| | |
| --- | --- |
| shape | `divides(3)`, `is_between(100, 200)` |
| cost | the body is no longer a constant, so it must be a function evaluated per row rather than a mask computed once |
| today | `macros.json` holds `name` + `body` + `kind`, and a body may not chain |

A macro is expanded into its body at the AST and the result is evaluated once
per rule text, cached against the rule epoch. A body with an argument is not
that: the argument is only known at call time, so the body becomes a function
that re-runs per row, and the cache key has to carry the argument as well as the
text.

The cost a user pays without it. `divides(3) and divides(5) and divides(7)` is
`n % 3 == 0 and n % 5 == 0 and n % 7 == 0`, and the divisor count is the point:
neither form can be written once and extended.