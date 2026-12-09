# `interactive_visualization/` — a look through the window

The simple version. It renders the $(M_1, K, M_2)$ moment hierarchy as a
single interactive figure you can open in a browser, without installing or
running anything.

A peek into [`engine/`](../engine), for anyone who wants to see the space
before deciding to explore it properly. For the real thing — 3-D, every
control, the full filter engine — use the engine.

## Files

| file | what it is |
| --- | --- |
| `interactive_visualization.ipynb` | the notebook that produces the viewer |
| `interactive_visualization.html` | the precomputed viewer, self-contained and offline (shipped) |
| `carrier_10_000.csv` | the notebook's own 10k dataset |

## Opening it

The precomputed `interactive_visualization.html` ships with the repository. It
carries its own copy of Plotly and its data inline, so it needs nothing
installed and no server:

```
xdg-open interactive_visualization.html
```

It is also deployed to GitHub Pages by `.github/workflows/pages.yml`. To publish
your own copy, enable **Settings → Pages → Build and deployment → GitHub
Actions** and push to `main`; the workflow serves the viewer at the repository's
Pages URL. On any other static host it works the same way — it is one file with
no dependencies to fetch.

## What you can do in it

The three coordinates are $M_1 = \ln n$, the gcd defect $K(n)$, and
$M_2 = \sum_i a_i (\ln p_i)^2$. Points take the engine's `turbo` ramp over
$\Omega(n)$ (default) or $\omega(n)$, with equal steps per integer and a fixed
extent, on the engine's dark scene background.

Five dropdowns and a free divisibility input narrow the set client-side, so
filtering is instant and the file stays small:

| filter | shows |
| --- | --- |
| $\Omega(n)$ | total prime factors, in bands |
| $\omega(n)$ | distinct prime factors |
| structure | square-free, semiprime, prime powers, powerful, and complements |
| gcd defect $K(n)$ | the $K$ bands, including the primes at $K = 0$ |
| size | ranges of $n$ |
| divisibility | any divisor $d \ge 1$: keep the $n$ with $d \mid n$ |

Filters combine, the colour field switches between $\Omega$ and $\omega$, and
the point count updates as they change.

## Regenerating

The notebook reads its own copy, `carrier_10_000.csv`,
from this folder, runs from anywhere, and writes
`interactive_visualization.html` beside itself:

```
cd interactive_visualization
../.venv/bin/python -m jupyter interactive_visualization.ipynb
```

This overwrites the shipped file; commit the regenerated viewer so the hosted
copy stays in step with the notebook.