# `engine/` — the product

The full application. A 3-D, interactive, feature-rich explorer for the
$(M_1, K, M_2)$ coordinate system, and the one place a row of the dataset is
computed.

If [`interactive_visualization/`](../interactive_visualization) is the window,
this is the room.

## Running

```
cd engine
../.venv/bin/python main.py                    # launch the GUI
../.venv/bin/python main.py --selftest         # headless: loader + filter engine checks
../.venv/bin/python main.py --uitest           # real window, offscreen Qt; walks the controls
../.venv/bin/python main.py --generate         # regenerate the default dataset
../.venv/bin/python main.py --csv path.csv     # load a different carrier
```

The GUI needs a display. Both test modes run headless and are what to run
after a change.

## What it does

The coordinate system is $M_1 = \ln n$, the curvature $K(n)$, and
$M_2 = \sum_i a_i (\ln p_i)^2$. The first and third are averages over the
prime-factor distribution and alias; $K$ reads the distribution's
lopsidedness and does not.

- **3-D volume** — mode 0 plots $M_1$, mode 1 plots $M_2$
- **Filters** — one rule field, `filter()` and `highlight()`, over the loader
  columns and the eight named filters (`prime()`, `semiprime()`, …)
- **Named sets** — series and fibre stores for integers and fibre text
- **Metrics** — on-demand rows for integers beyond the loaded carrier
- **Sessions** — persisted state

Planned, in [`ENGINE_TASK.md`](ENGINE_TASK.md), in four phases:

- **Named filters** — reusable filters as call-syntax names: `semiprime()`
  expands to `Omega == 2`. A user column cannot shadow a canonical name.
- **Dynamic dataset expansion** — a user-supplied CSV keyed by $n$ contributes
  searchable columns; a series is the one-column case of this.
- **Two searches** — one filters, one highlights within the result.
- **A straighter UI** — controls give way to the search language.

None of it is built.

Two invariants the test suite pins, worth knowing before changing anything:
the default preset is the moment-fibre projection $(M_1, K, M_2)$, and
$M_1 = \ln n$ so that $\exp(M_1) = n$ reconstructs the carrier.

## Layout

| path | contents |
| --- | --- |
| `main.py` | entry point and argument parsing |
| `ui_main.py` | window, view modes, control wiring |
| `vispy_canvas.py` | the 3-D scene |
| `filter_engine.py` | boolean mask layers |
| `metrics.py` | on-demand rows for integers beyond the carrier |
| `dataset_generator.py`, `dataset_loader.py` | where a row is computed (`core_row`), and its inverse |
| `series_store.py`, `fibre_store.py` | named sets, as text so membership re-derives |
| `session_store.py` | session persistence |
| `tests/selftest.py`, `tests/uitest.py`, `tests/uitest_*.py` | the headless suite, the UI test entry point, and its 13 per-area modules |
| `datasets/` | the canonical carriers, symlinked as [`datasets/`](../datasets) |
| `ENGINE_TASK.md` | planned work, in phases — not built |
| `DATASET_SCHEMA_WIP.md` | schema inventory and open decisions — work in progress, not a specification |

[`UI_RULES.md`](UI_RULES.md) covers the interface conventions.

## Generated files

`datasets/`, `series/`, `fibres/` and `session.json` are written at runtime.
Editing them by hand is possible but they will be overwritten.