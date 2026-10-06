# Ideas

Considered, not scheduled. An idea moves here once it is understood well enough
to be written down and not yet wanted.

Planned work is [`FEATURE_BACKLOG.md`](FEATURE_BACKLOG.md).

## Exponent tail

$T(n)=\sum_i p_i^{-(a_i+1)}$, the sum over the prime factors of $n$ of the
reciprocal power. Only proposal of the three floated in the schema discussion;
`excess_variance` duplicated `exponent_variance` and `exponent_profile` was the
`factorization` multiset resorted.

| | |
| --- | --- |
| shape | a new per-row scalar column, O(ω(n)) |
| claim | the hidden engine behind the inverted arch / the fine-structure residual that breaks mirror symmetry between $j$ and $k-j$ fibres |
| reason not done | a research claim without evidence — nothing in the repo queries it |
| route in | validate it against the datasets first; then it is a candidate for an `[open]` DRAFT row |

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

## CSV Export

CSV Export Engine: A quick export button to download the currently filtered subset, custom query results, or overlay dataframes for external analysis in Python or Mathematica.

## Screenshots

Screenshot / Canvas Capture: A feature to snap high-resolution renders of the coordinate visualization canvas for papers, presentations, or sharing anomalies.