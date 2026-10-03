# `notebooks/` — the archive

Settled notebooks. Nothing here is under active revision; each one is
finished enough to be read by someone who was not there when it was written.

A topic starts in [`workspace/`](../workspace) and arrives here once its
mathematics stops moving. One folder per notebook, folder named after the
notebook.

## The graded corpus

Six notebooks, one per structural thread of the $K(n)$ programme:

| folder | derives |
| --- | --- |
| [`scalar_curvature/`](scalar_curvature) | the scalar $K(n)$ itself |
| [`object_and_spectrum/`](object_and_spectrum) | the operator $B_n$ and the shell algebra |
| [`inversion_and_strata/`](inversion_and_strata) | the inverse $n \mapsto B_n$, and every stratum that inverts |
| [`detectors/`](detectors) | $D(n)$, $V_3$, $A(n)$, the ultrametric |
| [`cost_and_conditioning/`](cost_and_conditioning) | curvature bounds, CG termination, the float64 ceiling |
| [`evidence_discipline/`](evidence_discipline) | the rules, the carried errors run to failure, the open problems |

## Arrived from the workspace

| folder | what it settles |
| --- | --- |
| [`isomer-finder/`](isomer-finder) | distinct integers sharing the same exact $K(n)$ |
| [`fibre_convergence/`](fibre_convergence) | $p^k \sim p^{k-1}q \sim pqrs$: the $M_2$ excess is a variance of the log-fibre, $pK \to \omega(n)$ splits the chain, and the residual inside a group is an exponent tail |

## Running them

Each notebook is self-contained and locates `engine/` by walking up from
the working directory, so any of these works from anywhere in the tree:

```
../.venv/bin/python -m jupyter notebooks/scalar_curvature/scalar_curvature.ipynb
```

Every claim carries one of six grades: `PROVED`, `VERIFIED`, `EMPIRICAL`,
`OPEN`, `DISPROVED`, `CLAIMED`. The claims tables near the end of each
notebook are the index.