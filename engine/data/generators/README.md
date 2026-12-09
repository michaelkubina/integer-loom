# Dataset generators

Every `.py` file in this folder is a generator. There is no registry and no
manifest to edit: the file is the registration. `--generate` runs each one and
writes its CSV into `../datasets/`.

`m3_generator.py` is the worked example: the third logarithmic moment
$M_3(n)=\sum_i e_i(\ln p_i)^3$, a column the carrier does not already have.

## The contract

A generator is one module exposing

```python
def generate(max_n, out_path):
    ...
    return frame
```

- `max_n` is the total carrier size. Rows are `n = 2..max_n`.
- `out_path` is the file to write. Create the parent, write the CSV, and return
  the frame (the caller does not use the return value, but it helps tests).
- The CSV has `n` plus one or more numeric fields. Floats are safest; a string
  field is accepted by the loader but is not usable in numeric rules.

Name the module `<field>_generator.py`; the dataset takes the prefix, so
`m3_generator.py` writes `m3.csv` and its columns become rule fields.

## Adding one

1. Copy `m3_generator.py` to `my_field_generator.py`.
2. Change the computation and the column name. Prefer a column the carrier does
   not have; a duplicate adds nothing.
3. Run `../.venv/bin/python main.py --generate` from `engine/`.
4. Tick `my_field.csv` in the **Datasets** picker.

Generators may import helpers from `app.data.dataset_generator` (`build_spf`,
`factor_exps`, `divisors`, `divisor_entropy`, …) and from the standard library.
Keep them deterministic and independent: one generator may not read another's
output.

Generated CSVs are not tracked; see [`../datasets/README.md`](../datasets/README.md).
