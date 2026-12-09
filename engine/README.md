# Integer Loom
## Explore the fabric of integer space.
*A visual engine for exploring the relationships between arithmetic properties of integers.*

# `engine/` — the product

The full application. A 3-D, interactive, feature-rich explorer for the
$(M_1, K, M_2)$ coordinate system, and the one place a row of the dataset is
computed.

If [`interactive_visualization/`](../interactive_visualization) is the window,
this is the room.

This is an educational, interactive artifact. The code is AI-assisted and
human-directed; the mathematics is classical and no novelty is claimed. See the
[repository README](../README.md) for the full disclaimer and the grain of salt
about correctness.

## Running

```
cd engine
../.venv/bin/python main.py                    # launch the GUI
../.venv/bin/python main.py --selftest         # headless: loader + filter engine checks
../.venv/bin/python main.py --uitest           # real window, offscreen Qt; walks the controls
../.venv/bin/python main.py --size 100000     # total carrier n<=N (settings default: 100k)
../.venv/bin/python main.py --generate         # regenerate the carrier and every dataset
```

`data/settings.json` has two sizes. `total_carrier_size` (default 100k) is
what the carrier and every generated dataset cover; `loaded_carrier_size`
(default 100k) is the slice ingested into the engine. Changing the total
regenerates everything; changing the loaded size only re-ingests. There is one
carrier file, `data/carriers/carrier_<N>.csv`, generated on demand.

The GUI needs a display. Both test modes run headless and are what to run
after a change (on a small 100k carrier, for speed).

## What it does

The coordinate system is $M_1 = \ln n$, the gcd defect $K(n)$, and
$M_2 = \sum_i a_i (\ln p_i)^2$. The first and third are averages over the
prime-factor distribution and alias; $K$ reads the distribution's
lopsidedness and does not.

- **3-D volume** — mode 0 plots $M_1$, mode 1 plots $M_2$
- **Filters** — one rule field, `filter()` and `highlight()`, over the loader
  columns, fields from `datasets/`, and the named filters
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
| `app/ui/colors.py` | the count ramp and its translucency |
| `app/ui/theme.py` | loads the `.qss` and scene colours, and the chrome metrics |
| `app/ui/sidebar_manager.py`, `app/ui/macro_manager.py` | the bar's own panels |
| `app/ui/popover_manager.py` | popover geometry and the click-away filter |
| `app/ui/session_manager.py` | applies a saved session to the window |
| `app/ui/rule_help.py`, `app/ui/mouse_schema.py` | the help renderer, the orbit gesture contract |
| `app/core/filter_engine.py` | boolean mask layers |
| `app/core/rule_text.py` | rule-text splitting and composition |
| `app/data/dataset_generator.py`, `app/data/dataset_loader.py` | where a row is computed (`core_row`), and its inverse |
| `app/data/series_store.py` | named sets, as text so membership re-derives |
| `app/data/macro_store.py`, `macros/` | named filters: the engine's nine, fixed, and yours |
| `app/data/session_store.py`, `app/data/screenshot.py` | session persistence; tiling and writing a PNG |
| `tests/selftest.py`, `tests/uitest.py`, `tests/uitest_*.py` | the headless suite, the UI test entry point, and its per-area modules |
| `data/themes/` | the shipped themes: one complete `.qss` each, plus `.scene.json` for the canvas |
| `data/generators/` | one module per generator; `m3_generator.py` is the worked example |
| `data/carriers/` | the one carrier, regenerated when the total size changes |
| `data/datasets/` | one CSV per field set, keyed by `n`; generated or your own |
| `data/datasets_manifest.json` | how each generated or materialized dataset was built |
| `IDEAS.md` | considered, not scheduled |
| `docs/CARRIER_SCHEMA.md` | the authority for what a carrier carries |

[`UI_RULES.md`](docs/UI_RULES.md) covers the interface conventions, and
[`UI_ENGINE_RULES.md`](docs/UI_ENGINE_RULES.md) the constraints behind them.

## Data files

`data/carriers/`, `data/datasets/`, `data/datasets_manifest.json`,
`data/settings.json` and `data/session.json` are local artifacts, not tracked.
Only the standard `carrier_100_000.csv` ships; every other size and every
generated dataset is rebuilt by `--generate`. A hand-written CSV in
`data/datasets/` is yours and is never overwritten unless a generator has the
same name.

`data/macros/`, `data/series/` and `data/themes/` are the other way round: the
file is the store.