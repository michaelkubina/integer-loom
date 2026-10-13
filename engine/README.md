# IntegerLoom
## Explore the fabric of integer space.
*A visual engine for exploring the relationships between arithmetic properties of integers.*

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
../.venv/bin/python main.py --size 100000     # carrier size n<=N (settings default: 100k)
../.venv/bin/python main.py --generate         # regenerate the carrier of the set size
../.venv/bin/python main.py --csv path.csv     # load a specific carrier
```

The size in `data/settings.json` (default 100k, light enough for the 3-D
view) is the carrier in use; a missing carrier is generated on demand rather
than precomputed for every size.

The GUI needs a display. Both test modes run headless and are what to run
after a change (on a small 100k carrier, for speed).

## What it does

The coordinate system is $M_1 = \ln n$, the gcd defect $K(n)$, and
$M_2 = \sum_i a_i (\ln p_i)^2$. The first and third are averages over the
prime-factor distribution and alias; $K$ reads the distribution's
lopsidedness and does not.

- **3-D volume** — mode 0 plots $M_1$, mode 1 plots $M_2$
- **Filters** — one rule field, `filter()` and `highlight()`, over the loader
  columns, your own fields from `datasets/`, and the named filters
  (`prime()`, `semiprime()`, …)
- **Named sets** — series and fibre stores for integers and fibre text
- **Sessions** — persisted state

Two invariants the test suite pins, worth knowing before changing anything:
the default preset is the moment-fibre projection $(M_1, K, M_2)$, and
$M_1 = \ln n$ so that $\exp(M_1) = n$ reconstructs the carrier.

## Layout

| path | contents |
| --- | --- |
| `main.py` | entry point and argument parsing |
| `app/ui/window.py` | window, view modes, control wiring |
| `app/ui/canvas.py` | the 3-D scene |
| `app/ui/camera.py` | free-fly camera: shared up axis, mouse look, flight |
| `app/ui/colors.py` | point colours: lightening blend, count ramp |
| `app/ui/theme.py` | the theme and ramp store, with WCAG contrast validation |
| `app/core/filter_engine.py` | boolean mask layers |
| `app/data/dataset_generator.py`, `app/data/dataset_loader.py` | where a row is computed (`core_row`), and its inverse |
| `app/data/series_store.py` | named sets, as text so membership re-derives |
| `app/data/macro_store.py`, `macros/` | named filters: the engine's eight, fixed, and yours |
| `app/data/session_store.py` | session persistence |
| `tests/selftest.py`, `tests/uitest.py`, `tests/uitest_*.py` | the headless suite, the UI test entry point, and its 14 per-area modules |
| `data/themes/` | the shipped themes, as JSON data |
| `carriers/` | the canonical carriers, reachable from the root as `datasets/` |
| `datasets/` | your own fields, keyed by `n`; tick a file to use its columns |
| `IDEAS.md` | considered, not scheduled |
| `docs/CARRIER_SCHEMA.md` | the authority for what a carrier carries |

[`UI_RULES.md`](UI_RULES.md) covers the interface conventions.

## Generated files

`carriers/`, `series/` and `datasets/session.json` are written at runtime.
Editing them by hand is possible but they will be overwritten.

`macros/` and `datasets/` are the other way round: the file is the store.