# K(n) Explorer

> # Disclaimer
> This repository explores the gcd defect and the modular arithmetic of $\mathbb{Z}/n\mathbb{Z}$ through an interactive, AI-assisted research workflow.
> * **The Core Math:** I am a hobbyist investigator, not a professional mathematician. While I have deeply scrutinized, verified, and take full ownership of the foundational definitions and closed forms in the canonical core, much of the wider mathematical landscape here was developed with extensive AI assistance. There are portions of the advanced derivations and transformations that go beyond my formal mathematical training.
> * **Code & Execution:** The Jupyter notebooks and the visualization engine were written entirely by AI models, operating under my strict orchestration. Every module, test, and structural decision passes through my personal evaluation, direction, and curiosity-driven questions. It is not an autonomous loop; it is a collaborative dialogue where I guide the vision, and the AI constructs the execution.
> * **Claims & Correctness:** While the canonical core is rigorously grounded, the notebooks, scripts, and exploratory paths represent a working sandbox of computational experiments. I do not claim absolute mathematical infallibility for every peripheral exploration. This project stands as an open invitation to follow a chain of questions, verify the code, and explore where curiosity leads.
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

**On the `-1` in `K`.** It is not an arbitrary shift and it should not be
removed. It is the exclusion of the trivial $j=0$ eigenvalue — the $k=0$
summand is exactly $(n-1)^2$ for every $n$ — and it is simultaneously what makes
$K(n) = \operatorname{Var}(\lambda)/\bar\lambda^2$, the squared coefficient of
variation of the spectrum, dimensionless with a meaningful zero attained exactly
at primes. Both facts are verified in [`notebooks/gcd-defect/gcd-defect.ipynb`](notebooks/gcd-defect/gcd-defect.ipynb).
See §2.6 of that notebook for why the alternatives are worse.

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

### `workspace/` — the working directory

Empty by design, and disposable. A topic that is still moving lives here in a folder of its own:
the source note plus whatever notebook is being written against it. Nothing here is graded and
nothing reads it.

When the mathematics settles, the notebook moves to `notebooks/<name>/` and the note is left
behind. That is the whole lifecycle:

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
../.venv/bin/python main.py --generate         # regenerate the dataset
../.venv/bin/python main.py --csv path.csv     # load a different carrier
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
| `app/core/filter_engine.py` | boolean mask layers; fifteen default classes from the loader flags, plus lazy cached custom expressions |
| `app/data/dataset_generator.py` / `app/data/dataset_loader.py` | the one place a row is computed (`core_row`), and its inverse |
| `app/data/series_store.py` | named integer sets plus colours, under `engine/series/` |

| `app/data/session_store.py` | session persistence |
| `tests/selftest.py`, `tests/uitest.py`, `tests/uitest_*.py` | the headless suite, the UI test entry point, and its 13 per-area modules |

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

At the project root, `interactive_visualization/` is the standalone viewer. It renders the
$(M_1, K, M_2)$ moment hierarchy as an interactive Plotly figure, with dropdown filters on
$\Omega$, $\omega$, structure, the gcd defect $K$ and $n$, applied client-side so the file stays
small; the legend filters by arithmetic class. It reads its data from `datasets/` —
`spectral_geometry_dataset_10_000.csv` (9,999 rows) by default, resolved by walking up the tree, so
it runs from anywhere. Point it at the 100k or 1m file in `datasets/` with `DATASET` if you want
more, though the browser slows well before 1m.

### `datasets/` — the precomputed carriers

| file | rows |
| --- | ---: |
| `spectral_geometry_dataset_1_000.csv` | 999 |
| `spectral_geometry_dataset_10_000.csv` | 9,999 |
| `spectral_geometry_dataset_100_000.csv` | 99,999 |
| `spectral_geometry_dataset_1_000_000.csv` | 999,999 |

`n` runs from 2 to $N$, so a file of $N-1$ rows holds the integers $2 \dots N$. Regenerate any
of them with the generator, which takes the output path and the range end:

```
cd engine
../.venv/bin/python app/data/dataset_generator.py --out ../datasets/spectral_geometry_dataset_10_000.csv --max 10000
```

`interactive_visualization/` is the only consumer that reads this folder directly.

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

`requirements.txt` declares the project's dependencies: 15 pins, of which **six
are imported anywhere in the code** — `numpy`, `pandas`, `sympy`, `PySide6`,
`vispy`, `plotly` — and nine more are the notebook runtime. Versions are pinned
to the tested venv (Python 3.13.5).

```sh
.venv/bin/python -m pip install -r requirements.txt
```

The `.venv/` also carried packages that no import in this repository reaches.
They are named in the closing comment of `requirements.txt`. That `.venv/` did
not survive the restore, so none of them are installed now.
