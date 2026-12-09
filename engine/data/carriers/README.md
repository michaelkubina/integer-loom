# `carriers/` — the single carrier

The engine reads exactly one carrier, `carrier_<N>.csv`, where `N` is
`total_carrier_size` in `../settings.json` (default 100,000). Changing the
total replaces this file; changing `loaded_carrier_size` only changes how much
of it enters the engine.

`n` runs from 2 to $N$, so a file of $N-1$ rows holds the integers $2 \dots N$.
Each row carries 18 columns: the exact and floating gcd defect, the prime
counts, the divisor functions, and the prime factorisation in text. The schema
is specified in [`engine/docs/CARRIER_SCHEMA.md`](../../docs/CARRIER_SCHEMA.md).

## Regenerating

From the engine directory:

```
cd engine
../.venv/bin/python main.py --generate
```

This regenerates the carrier at the configured total size and rebuilds every
generated dataset. The generator can also be called directly:

```
cd engine
../.venv/bin/python app/data/dataset_generator.py --out data/carriers/carrier_100_000.csv --max 100000
```

Only `*.csv` is read; this README is ignored by the loader.

Read-only by convention: nothing should write here except the generator.
