# Your own fields

A `.csv` here becomes filter columns. Drop a file in, then tick it in the
**Data** popover under *Your datasets*.

| column | meaning |
| --- | --- |
| `n` | required. The key. Each `n` may appear once. |
| anything else | one or more fields, any name a rule is not already using |

The file is the store. There is no save here and nothing to build a dialog
for — you write the CSV and the engine reads it.

## What it does not do

- **It does not add points.** A row of yours that names an `n` the carrier does
  not carry is left out, and the count is reported when you tick the file. It is
  never computed: K(n) for a large `n` is expensive, and a filter column is not a
  request for new numbers.
- **It does not replace anything.** A field may not be named after a column, a
  function, or another user dataset's field. That is refused at load, with the
  reason.
- **It does not invent a value.** A row your file does not mention is *missing*,
  not zero and not `False`. A missing value satisfies nothing, not even the
  negation of a test: `not (field > 1)` will not select a row you have no data
  for.

## In a rule

    delta > 1                  a field of yours, or a built-in column
    prime()                     a named filter
    in_series('my-set')         a series

The shape tells them apart, so a series and a field may share a name.

`int`, `float`, `bool`, `string` and ISO dates all work. Dates compare as
strings, which is the date order for ISO-8601.