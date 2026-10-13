# Search Bar Help

Type a condition and the cloud is filtered as you type. There is no apply button; the field waits 250 ms after you stop before it runs, so a half-typed rule is not evaluated on every keystroke.

Read the status line to the right rather than the field. It shows the **composed** query -- your rule together with every series you have defined -- and how many rows that selects. A rule that does not parse says *invalid rule* and leaves the last good filter on screen, so a typo narrows nothing instead of blanking the view.

## The search bar

Type a condition and the cloud is filtered as you type. There is no apply button; the field waits 250 ms after you stop before it runs, so a half-typed rule is not evaluated on every keystroke.

Read the status line to the right rather than the field. It shows the **composed** query -- your rule together with every series you have defined -- and how many rows that selects. A rule that does not parse says *invalid rule* and leaves the last good filter on screen, so a typo narrows nothing instead of blanking the view.

## How it combines with the rest of the window

The whole filter is one expression, and there are two kinds of term. They combine differently:

- **OR** with the series. These answer *which integers*, and they are alternatives to each other.
- **AND** with the field itself, which answers *which integers qualify*. A row has to satisfy both.

So a rule can only narrow a selection, never widen one, and the status line is the authoritative statement of what was asked for. An empty field with no set defined is *no filter* and selects everything; a selection with nothing in it is still reachable, by writing a rule that matches nothing.

Three kinds of thing are named here, and the shape tells them apart. `delta` is a field, `delta()` is a named filter, and `in_series('delta')` is a series. A series and a field may therefore share a name: each shape finds its own.

## The language

A rule is a Python expression evaluated once over the whole column at a time, so every name below is an array with one entry per row and every operator acts on all of them together.

### Comparisons and logic

| You write | It is | Notes |
|-----------|-------|-------|
| `a == b` `!=` `<` `<=` `>` `>=` | element-wise comparison | the ordinary ones; `==` is exact, on numbers and on text |
| `a and b` `a or b` `not a` | `<code>&</code> | `<code>|</code>` `<code>~</code>` | on masks, so `and` is not a short circuit |
| `a in (1, 2, 3)` `not in` | `isin(a, (1, 2, 3))` | any membership test is `isin`, on a literal or a column; a literal needs parentheses |
| `+ - * / // % **` | arithmetic | element-wise, so `n % 4` is a column of residues |
| `0.5` `1e6` `'text'` | literals | quote the text; there are no other string types |

### Functions

| Name | What it does |
|------|--------------|
| `isin` | membership as a function: `isin(n, (6, 28, 496))` is the same as `n in (6, 28, 496)` |
| `len` | length, a scalar, so `len(x) > 0` is true for every row |
| `abs` | absolute value, element-wise |
| `min` | minimum of the whole column, so a scalar: `min(K) < max(K)` is true for every row |
| `max` | maximum of the whole column, and therefore a scalar too |
| `sum` | sum of the whole column, a scalar |
| `int` | truncate towards zero, element-wise |
| `float` | to float, element-wise |
| `fibre` | the rows whose factorisation matches a fibre pattern, as a mask: `fibre('2^2 3^2', 'starts')`. The four modes are `contains` (the core anywhere in the number), `starts` (no prime below the core's first one), `ends` (no prime above its last one) and `ray` (the whole-number multiples of the core's exponents). `x` wildcards either side: `x^2` is any prime to the second power, `2^x` is the prime 2 to any power |

### Worth knowing

- **A bare number means *not zero*.** `K` on its own selects every row where K is non-zero, which is every composite and nothing else. A rule that reads as a mistake is usually this.

- **Chained comparisons do not work.** `0.2 < K < 0.5` reports *invalid rule*. Python's own `and` between two arrays asks whether an array is true, which raises. Write `K > 0.2 and K < 0.5` instead: the engine turns that into an element-wise `&` on the two masks.

- **`and` does not short-circuit.** It becomes `&` on two full-length masks, so both sides are always evaluated. That is what makes a rule a filter and not a program, and it is why both sides must be valid even when one is false.

- **Text compares exactly, and case matters.** `K_exact == '1/2'` works. `'Prime'` matches nothing.

- **`and` does not short-circuit.** It becomes `&` on two full-length masks, so both sides are always evaluated. That is what makes a rule a filter and not a program, and it is why both sides must be valid even when one is false.

## Numbers you can query

These are the columns a rule may name. *flag* stands alone as a condition, *number* wants a comparison, *text* wants quotes.

| Name | Kind | Meaning |
|------|------|---------|
| `n` | number | the integer itself, the column every rule is about |
| `K` | number | K(n), the paper's ratio: exactly 0 for every prime, in (0,1) otherwise |
| `K_exact` | text | K(n) as a reduced fraction string, e.g. '1/2'. Quote it, and compare exactly: '2/4' is stored reduced and will not match |
| `M1` | number | the first logarithmic moment, sum_i e_i ln p_i, which is ln n exactly by construction: the x axis of both views and the nearest thing the rule language has to a logarithm |
| `M2` | number | the second logarithmic moment, sum_i e_i (ln p_i)^2; the spread of the log-prime weights |
| `Omega` | number | total number of prime factors, counting repeats, so 8 = 2^3 is Omega 3 and 216 = 2^3*3^3 is Omega 6 |
| `omega` | number | number of *distinct* prime factors, so 8 = 2^3 is omega 1. The two differ on every non-squarefree n, which is most of them |
| `phi` | number | Euler's totient, the count of integers below n that are coprime to it |
| `sigma` | number | sum of the divisors |
| `tau` | number | number of divisors |
| `rad` | number | the radical: the product of the distinct primes dividing n |
| `max_exponent` | number | the largest exponent in the factorisation |
| `number_of_prime_power_factors` | number | how many distinct primes occur to a power of 2 or more |
| `exponent_variance` | number | spread of the exponents around their mean; 0 when they are all equal |
| `smallest_prime_factor` | number | the first prime dividing n, so smallest_prime_factor == 2 is the evens |
| `largest_prime_factor` | number | the last prime dividing n; the span from it to smallest_prime_factor is how spread out the factorisation is |
| `divisor_entropy` | number | Shannon entropy of the normalised divisor distribution d/sigma, in [0, 1]: how evenly the divisors share the total. 0 when there is only one of them |

### Functions

| Name | What it does |
|------|--------------|
| `isin` | membership as a function: `isin(n, (6, 28, 496))` is the same as `n in (6, 28, 496)` |
| `len` | length, a scalar, so `len(x) > 0` is true for every row |
| `abs` | absolute value, element-wise |
| `min` | minimum of the whole column, so a scalar: `min(K) < max(K)` is true for every row |
| `max` | maximum of the whole column, and therefore a scalar too |
| `sum` | sum of the whole column, a scalar |
| `int` | truncate towards zero, element-wise |
| `float` | to float, element-wise |
| `fibre` | the rows whose factorisation matches a fibre pattern, as a mask: `fibre('2^2 3^2', 'starts')`. The four modes are `contains` (the core anywhere in the number), `starts` (no prime below the core's first one), `ends` (no prime above its last one) and `ray` (the whole-number multiples of the core's exponents). `x` wildcards either side: `x^2` is any prime to the second power, `2^x` is the prime 2 to any power |
| `in_series` | series membership: `in_series('carmichael')` selects the carmichael numbers you pasted |

### Worth knowing

- **A bare number means *not zero*.** `K` on its own selects every row where K is non-zero, which is every composite and nothing else. A rule that reads as a mistake is usually this.

- **Chained comparisons do not work.** `0.2 < K < 0.5` reports *invalid rule*. Python's own `and` between two arrays asks whether an array is true, which raises. Write `K > 0.2 and K < 0.5` instead: the engine turns that into an element-wise `&` on the two masks.

- **`and` does not short-circuit.** It becomes `&` on two full-length masks, so both sides are always evaluated. That is what makes a rule a filter and not a program, and it is why both sides must be valid even when one is false.

- **Text compares exactly, and case matters.** `K_exact == '1/2'` works. `'Prime'` matches nothing.

- **`and` does not short-circuit.** It becomes `&` on two full-length masks, so both sides are always evaluated. That is what makes a rule a filter and not a program, and it is why both sides must be valid even when one is false.

- **Text compares exactly, and case matters.** `K_exact == '1/2'` works. `'Prime'` matches nothing.

### Comparative questions take the set as an argument

| `semiprime()` | `Omega == 2` | semiprimes |
| `squarefree()` | `omega == Omega` | squarefree numbers |
| `perfect()` | `sigma == 2 * n` | perfect numbers |
| `abundant()` | `sigma > 2 * n` | abundant numbers |
| `deficient()` | `sigma < 2 * n` | deficient numbers |
| `powerful()` | `(n // rad) % rad == 0` | every prime exponent >= 2 |
| `general_composite()` | `K != 0` | non-prime numbers |

## Series

Series are named integer sets you paste or load from `engine/data/series/`. They are reachable through `in_series('name')` and appear in the help with their row counts.

## Worked examples

| Rule | Selects |
|------|---------|
| `Omega == 2` | semiprimes and prime powers, by the repeated count |
| `omega == 1` | the prime powers, by the distinct count: 8 and 4 both |
| `Omega == 2 and omega == 2` | semiprimes exactly: two factors, neither repeated |
| `Omega == omega` | squarefree, spelled as an equality between the two counts rather than using the flag |
| `n % 4 in (1, 3)` | the odd residues; `in` takes a tuple |
| `sigma == 2*n` | the perfect numbers, arithmetic rather than the flag |
| `phi / n > 0.5` | n whose coprimes are dense, i.e. built from small primes |
| `tau > 2*omega` | more divisors than the distinct-prime count allows |
| `Omega > omega` | the non-squarefree rows: 39% of the carrier, and exactly the ones the two counts disagree about |
| `n // rad > 4` | n built mostly out of repeated primes |
| `max_exponent >= 3 and omega >= 2` | a cube or higher, and not alone |
| `abs(K - 1) < 0.05` | K near 1, using arithmetic and a function |
| `isin(n, (6, 28, 496, 8128))` | one small set, written by hand |
| `K_exact == '252/4489'` | one exact rational, by string. The value is reduced on the way in, so this only matches if the fraction is in lowest terms |
| `Omega >= 3` | three or more factors, counted with multiplicity |
| `in_series('giuga')` | a series you have pasted, by name |

## Named filters

Called with parentheses. The parentheses are the whole disambiguation: `prime()` is this filter, and `prime` is not a name at all.

| Name | Expands to | About |
|------|------------|-------|
| `prime()` | `K == 0` | primes |
| `prime_power()` | `omega == 1 and K != 0` | prime powers |
| `semiprime()` | `Omega == 2` | semiprimes |
| `squarefree()` | `omega == Omega` | squarefree numbers |
| `perfect()` | `sigma == 2 * n` | perfect numbers |
| `abundant()` | `sigma > 2 * n` | abundant numbers |
| `deficient()` | `sigma < 2 * n` | deficient numbers |
| `powerful()` | `(n // rad) % rad == 0` | every prime exponent >= 2 |
| `general_composite()` | `K != 0` | non-prime numbers |

## Series, fibre sets and the isocline

Series are named integer sets you paste or load from `engine/data/series/`. They are reachable through `in_series('name')` and appear in the help with their row counts.

The `fibre()` function lets you select rows by factorisation pattern (see Functions above). It replaces the former fibre set UI.

The K-isocline (same exact K(n)) is now expressed directly in rules via the `fibre()` function with appropriate patterns, rather than through a dedicated UI tool.

## What a rule cannot reach

The carrier also carries `factorization`, which no rule can name. `factorization` is a list of prime powers rather than a number, so there is nothing for a comparison to act on. The two counts, the largest exponent and the radicals give you everything it encodes, and the hover shows the whole fibre F(n).

A rule also cannot change the picture. It selects rows; the axes, the colouring and the camera are not part of the expression.