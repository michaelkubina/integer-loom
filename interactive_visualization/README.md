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
| `interactive_visualization.html` | the viewer, self-contained and offline |
| `interactive_visualization.ipynb` | the notebook that produces it |

## Opening it

The HTML carries its own copy of Plotly and its data inline, so it needs
nothing installed and no server:

```
xdg-open interactive_visualization.html
```

Served from a repository, it works the same way on GitHub Pages or any
static host — it is one file with no dependencies to fetch.

## What you can do in it

The three coordinates are $M_1 = \ln n$, the gcd defect $K(n)$, and
$M_2 = \sum_i a_i (\ln p_i)^2$. Points are coloured by arithmetic class, and
the legend filters by class.

The class colours are **turbo**, the same colormap the engine uses, sampled
across its vibrant middle and running cool to warm with the class order —
structured classes read blue-to-yellow, and the bulk composites sit orange
rather than grey. The engine applies the same 0.85 alpha.

Five dropdowns narrow the set client-side, so filtering is instant and the
file stays small:

| filter | shows |
| --- | --- |
| $\Omega(n)$ | total prime factors, in bands |
| $\omega(n)$ | distinct prime factors |
| structure | square-free, semiprime, prime powers, powerful, and complements |
| gcd defect $K(n)$ | the $K$ bands, including the primes at $K = 0$ |
| size | ranges of $n$ |

Filters combine, and the point count updates as they change.

## Regenerating

The notebook reads [`datasets/`](../datasets) by walking up the tree, so it
runs from anywhere. It defaults to the 10k carrier:

```
cd interactive_visualization
../.venv/bin/python -m jupyter interactive_visualization.ipynb
```

Point `DATASET` at the 100k or 1m file for more; the browser slows well
before 1m.