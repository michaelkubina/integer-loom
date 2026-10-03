# `canonical-math/` — the authority

The single authoritative description of the closed form of $K(n)$, and the
reference implementation that goes with it.

Everything else in this repository derives from what is here. If the other
documents disagree with this layer, this layer is right and the others are
wrong.

## Files

| file | contents |
| --- | --- |
| `canonical-math.md` | the paper. The closed form of $K(n)$ and the inverse arithmetic machine, section by section |
| `canonical-math-appendix.md` | statements about $K(n)$ on special classes of $n$. Not part of the pipeline, and not needed by it |
| `canonical-machine.ipynb` | the executable companion: the same pipeline, section for section, in code |

## The paper

Twelve sections. The construction starts from a single integer $n>1$ with no
factorization supplied, builds the modular multiplication family
$B_a|x\rangle = |ax \bmod n\rangle$, and extracts its intrinsic gcdstructure. From that one structure it obtains both $K(n)$ and the complete
prime factorization of $n$.

The reduction is what makes it cheap: $\operatorname{Tr}(B_a)=\gcd(a-1,n)$ in
closed form, so the matrices are never formed. The family collapses to the
labelled gcd profile $G_n$ in one step, and

$$K(n)=\frac{\sum_{k=0}^{n-1}(\gcd(n,k)-1)^2}{(n-1)^2}-1$$

falls out. From the same profile the divisors, the exponents and the primes
follow, at $O(n)$ gcd evaluations rather than trial division.

## What is not claimed

§12 is explicit about the limit, and the limit matters. What is established
is the inversion of the **labelled** gcd profile. Whether the **unlabelled
spectrum** of $B_n$ alone determines $n$ is a separate question and it is
still open — see `notebooks/inversion_and_strata/` §4.3. Nothing here depends
on that answer.

## The notebook

`canonical-machine.ipynb` implements the paper and nothing else: 28 cellsfollowing the sections in order. Exact `Fraction` arithmetic throughout, so
$K(n)$ never degrades to a float anywhere. It builds the permutation matrices
only to audit the reduction in §2 and says so.
