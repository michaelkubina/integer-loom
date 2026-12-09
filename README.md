# Integer Loom

> # Disclaimer
> **Purpose.** This is an educational, interactive, visual artifact: a way to
> look at the integers and their gcd structure, not a research result.
>
> * **Vibe-coded and vibe-science'd, with a human in the loop.** The code,
>   notebooks and prose were written almost entirely by AI models under my
>   direction. I chose the questions, reviewed the output, and kept what
>   survived; I did not write most of it myself. It is a supervised,
>   human-in-the-loop workflow, not an autonomous one.
> * **No novelty is claimed for the mathematics.** The gcd-sum identities
>   underneath are classical (Pillai, Cesàro, Broughan, Tóth) and are cited as
>   such. What is offered here is a definition, a normalization, a coordinate,
>   and an interactive viewer.
> * **A grain of salt is warranted.** I am a hobbyist without formal training
>   in mathematics. The results here are elementary and can be checked by hand,
>   but they have not been reviewed by a professional mathematician, and errors
>   are possible. Treat the exploratory notebooks as a sandbox, not as authority.
>
>

The gcd defect $K(n)$, a normalized gcd-sum extracted from the labelled trace
profile of the modular-multiplication family on $\mathbb{Z}/n\mathbb{Z}$, and
the question this project actually
cares about: **does the prime-power architecture of $n$ survive passage from the
labelled operator to its unlabelled spectrum, and can it be recovered?**

The central object is the modular-multiplication family $B_n$ acting on
$\mathbb{Z}/n\mathbb{Z}$, with $B_n(a,a) = \gcd(n,a) - 1$. Its defect is

$$K(n) \;=\; \frac{\displaystyle\sum_{k=0}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2}{(n-1)^2} \;-\; 1,$$

and the natural three-dimensional coordinate is

$$\Phi(n) \;=\; \bigl(M_1(n),\, K(n),\, M_2(n)\bigr) \;=\; \bigl(\ln n,\; K(n),\; \textstyle\sum_i e_i (\ln p_i)^2\bigr).$$

Both definitions are quoted from `canonical-math/canonical-math.md` §3 and §10,
which is the authority. Nothing here restates them independently.

![Integer Loom at launch](assets/integer-loom.png)

*The engine at launch with the standard 100,000 carrier: the default
Moment-Fibre projection $(M_1, K, M_2)$ and the default oblique camera, with
the action bar, rule bar and count box visible.*

**On the `-1` in `K`.** It is not an arbitrary shift and it should not be
removed. The $k=0$ summand is exactly $(n-1)^2$ for every $n$, and subtracting
the resulting $1$ is what makes $K$ a pure shape statistic: with $\lambda$ the
eigenvalues of the shell matrix $B_n(x,y)=\gcd(n,x-y)-1$, one has
$K(n) = \operatorname{Var}(\lambda)/\bar\lambda^2$, the squared coefficient of
variation of the spectrum. It is dimensionless, with a meaningful zero attained
exactly at primes. The spectrum is set up in
[`notebooks/object_and_spectrum/`](notebooks/object_and_spectrum/), and the
three equal forms of $K$ are checked in
[`notebooks/gcd-defect/`](notebooks/gcd-defect/).

---

## The pillars

The repository is a layer model. Each pillar has a different job, and the
boundary between them is the point.

Most directories carry their own README describing what they are for; this
file is the map of how the layers relate.

| Pillar | Job |
| --- | --- |
| `canonical-math/` | the raw closed form for everything we do. The smallest and least volatile layer |
| `workspace/` | the working directory. A topic under exploration sits here while it is still moving |
| `engine/` | the core product. Makes the space explorable |
| `notebooks/` | the archive. Settled notebooks, each in a folder named after itself: six graded threads plus whatever has graduated out of `workspace/` |

### `canonical-math/` — the machinery

The raw closed forms, and nothing else:

| File | Contents |
| --- | --- |
| `canonical-math.md` | the closed form and the inverse arithmetic machine; the authority for every definition |
| `canonical-machine.ipynb` | the executable companion |

### `workspace/` — the publication note

The working directory holds the publication note `canonical-math.md` and nothing
else. Scratch notebooks stay local, untracked, and deliberately out of the
published tree. Nothing here is graded and nothing reads it.

When a topic settles, its notebook moves to `notebooks/<name>/` and the note is
left behind. That is the whole lifecycle:

| | |
| --- | --- |
| `workspace/` | in progress |
| `notebooks/` | settled, the archive |

The first topic to make that move was the arithmetic metameres, which graduated as
`notebooks/fibre_convergence/`.

See `AGENTS.md` for the rules on working here.

### `engine/` — the product

A PySide6 + vispy application for exploring the $(M_1, K, M_2)$ volume; the
code lives under `engine/app/` in three packages: `core/` (the engine),
`data/` (read/write) and `ui/` (window, canvas, camera, colours, help).

```
cd engine
../.venv/bin/python main.py                    # launch the GUI
../.venv/bin/python main.py --selftest         # headless: loader + filter engine checks
../.venv/bin/python main.py --uitest           # real window, offscreen Qt; walks the controls
../.venv/bin/python main.py --generate         # regenerate the carrier and every dataset
```

Run `--selftest` **and** `--uitest` after touching anything under `engine/`.
`--selftest` is headless and fast; `--uitest` builds the real window
under an offscreen Qt platform and exercises the controls, the mouse schema and
both view modes, which is what catches GUI regressions the headless pass cannot
see.

The pieces:

| Module | Role |
| --- | --- |
| `main.py` | entry point and argument parsing |
| `app/ui/window.py` | window, view modes, control wiring |
| `app/ui/canvas.py` | the 3-D scene; mode 0 plots $M_1=\ln n$, mode 1 plots $M_2$ |
| `app/ui/camera.py` | free-fly camera: shared up axis, mouse look, flight |
| `app/ui/colors.py` | point colours: lightening blend, count ramp table |
| `app/core/filter_engine.py` | boolean mask layers and lazy, cached rule evaluation over carrier columns, datasets, macros and series |
| `app/data/dataset_generator.py` / `app/data/dataset_loader.py` | the one place a row is computed (`core_row`), and its inverse |
| `app/data/series_store.py` | named integer sets plus colours, under `engine/data/series/` |
| `app/data/session_store.py` | session persistence |
| `tests/selftest.py`, `tests/uitest.py`, `tests/uitest_*.py` | the headless suite, the UI test entry point, and its 16 per-area modules |

Two invariants the test suite pins, worth knowing before changing anything: the
default preset is the moment-fibre projection $(M_1, K, M_2)$, and $M_1 = \ln n$
so that $\exp(M_1) = n$ reconstructs the carrier.

### `notebooks/` — the archive

Eight notebooks, each in a folder named after itself.

Six carry the graded mathematics, one per structural thread:

| folder | derives |
| --- | --- |
| `gcd-defect/` | the gcd defect $K$ |
| `object_and_spectrum/` | the operator $B_n$ and the shell algebra |
| `inversion_and_strata/` | the inverse, and every stratum that inverts |
| `detectors/` | $D(n)$, $V_3$, $A(n)$, the ultrametric |
| `cost_and_conditioning/` | bounds on $K$, CG termination, the float64 ceiling |
| `evidence_discipline/` | the rules, the carried errors run to failure, the open problems |

Two more arrived as topics from `workspace/`:

| folder | what it settles |
| --- | --- |
| `isomer-finder/` | distinct integers with the same exact $K$ |
| `fibre_convergence/` | $p^k\sim p^{k-1}q\sim pqrs$: the $M_2$ excess is a variance of the log-fibre, $pK\to\omega(n)$ splits the chain, and the residual inside a group is an exponent tail |

At the project root, `interactive_visualization/` is the standalone viewer. Its notebook
renders the $(M_1, K, M_2)$ moment hierarchy as an interactive Plotly figure, with dropdown
filters on $\Omega$, $\omega$, structure, the gcd defect $K$ and $n$, applied client-side.
Points share one colour from the engine's ramp. The notebook reads its own
`carrier_10_000.csv` (9,999 rows) beside it, so it runs from anywhere. The precomputed
`interactive_visualization.html` ships in the repository and is deployed to GitHub Pages, so
the viewer opens with no build step; the notebook remains its source.

### `engine/data/carriers/` — the single carrier

The engine keeps one carrier, `carrier_<N>.csv`, where $N$ is
`total_carrier_size` from the local `engine/data/settings.json` (default 100,000).
`loaded_carrier_size` only controls how much of that file enters the engine;
it never rewrites the carrier or the generated datasets.

`n` runs from 2 to $N$, so a file of $N-1$ rows holds the integers $2 \dots N$.
Only the standard `carrier_100_000.csv` ships. Every other size, and every
generated dataset, is a local artifact rebuilt on demand:

```
cd engine
../.venv/bin/python main.py --generate
```

`engine/data/generators/` holds one worked example, `m3_generator.py`; its
README defines the contract for adding your own.

---

## Where the mathematics actually stands

Stated plainly:

- The forward direction is closed: $K(n)$ is computed exactly, with exact values
  on primes, prime powers and semiprimes, and is **unbounded**.
- **The unlabelled-spectrum injectivity is open.** The multiplicity fingerprint
  $W_n$ is defined and verified, and the triangularity argument underlying the
  recursion is sound, but the primitive sector is not yet identified.
- The full blind inverse theorem is therefore **promising, not established**.
- The deepest break is structural rather than computational: the Möbius
  transform that carries the arithmetic is indexed by the shell label $g$, and
  $g$ is exactly what an unordered spectrum cannot supply.

## Dependencies

`requirements.txt` declares the project's dependencies: 17 pins, of which
**seven are imported directly** — `numpy`, `pandas`, `sympy`, `PySide6`,
`vispy`, `plotly`, `markdown` — plus matplotlib, which vispy reaches by name,
and nine notebook-runtime packages. Versions are pinned to the tested venv
(Python 3.13.5).

```sh
.venv/bin/python -m pip install -r requirements.txt
```

## Citation

`CITATION.cff` carries the machine-readable citation. If you use the viewer or
the note, cite the repository; the note in `workspace/canonical-math.md` is the
mathematical reference.

## License

The code is released under the GNU General Public License, version 3 or later
(GPL-3.0-or-later). The mathematical note in `workspace/canonical-math.md` is
released under CC BY 4.0. See the repository's license file.
