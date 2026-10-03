# Closed Form and Inverse Arithmetic Machine

# 1. Input

Start with a single integer

$$
\boxed{n>1}.
$$

No factorization is supplied.

The construction associates to \(n\) a modular multiplication family, extracts its intrinsic gcd structure, and from the same structure obtains both

$$
K(n)
$$

and the complete prime factorization of \(n\).

The central object is the family

$$
\boxed{
B_n=\{B_a:a\in\mathbb Z/n\mathbb Z\}
}
$$

acting on

$$
|0\rangle,\ldots,|n-1\rangle
$$

by

$$
\boxed{
B_a|x\rangle=|ax\bmod n\rangle.
}
$$

---

# 2. Modular multiplication reduces to gcd

The trace of \(B_a\) counts fixed points.

A state \(|x\rangle\) is fixed iff

$$
ax\equiv x\pmod n,
$$

equivalently

$$
(a-1)x\equiv0\pmod n.
$$

The number of solutions modulo \(n\) is

$$
\gcd(a-1,n).
$$

Hence

$$
\boxed{
\operatorname{Tr}(B_a)=\gcd(a-1,n).
}
$$

Setting \(a=k+1\),

$$
\boxed{
\operatorname{Tr}(B_{k+1})=\gcd(n,k).
}
$$

Define the intrinsic gcd profile

$$
\boxed{
g_n(k)=\gcd(n,k),
\qquad 0\le k<n.
}
$$

Thus

$$
\boxed{
G_n=
\bigl(
\gcd(n,0),\gcd(n,1),\ldots,\gcd(n,n-1)
\bigr)
}
$$

is obtained directly from the labelled traces of the modular multiplication family.

The fundamental reduction is therefore

$$
\boxed{
B_n\longrightarrow G_n.
}
$$

---

# 3. Closed form for \(K(n)\)

Define

$$
S(n)=
\sum_{k=0}^{n-1}
\left(\gcd(n,k)-1\right)^2.
$$

Then

$$
\boxed{
K(n)
=
\frac{S(n)}{(n-1)^2}-1
}
$$

or explicitly,

$$
\boxed{
K(n)
=
\frac{
\displaystyle
\sum_{k=0}^{n-1}
(\gcd(n,k)-1)^2
}
{(n-1)^2}
-1.
}
$$

Therefore the complete forward \(K\)-chain is

$$
\boxed{
n
\longrightarrow
B_n
\longrightarrow
G_n
\longrightarrow
K(n).
}
$$

No factorization is required.

---

# 4. Prime floor

If \(n=p\) is prime,

$$
\gcd(p,k)=1
\qquad(1\le k<p),
$$

while

$$
\gcd(p,0)=p.
$$

Hence

$$
S(p)=(p-1)^2
$$

and

$$
\boxed{
K(p)=0.
}
$$

Conversely, if \(n\) is composite, it has a proper divisor \(d\), and

$$
\gcd(n,d)=d>1,
$$

so the gcd profile differs from the prime profile and

$$
K(n)>0.
$$

Therefore

$$
\boxed{
K(n)=0
\iff
n\text{ is prime}.
}
$$

Thus primes form the exact \(K=0\) floor.

---

# 5. The gcd profile is the complete divisor lattice

Every value of the gcd profile is a divisor of \(n\):

$$
\gcd(n,k)\mid n.
$$

Conversely, every divisor \(d\mid n\) occurs in the profile simply by taking

$$
k=d,
$$

because

$$
\gcd(n,d)=d.
$$

Therefore

$$
\boxed{
\{\gcd(n,k):0\le k<n\}
=
\{d:d\mid n\}.
}
$$

Hence \(G_n\) is an exact encoding of the complete divisor lattice of \(n\).

Restricting to \(1\le k<n\) gives the proper divisors:

$$
\boxed{
\{\gcd(n,k):1\le k<n\}
=
\{d:d\mid n,\;1\le d<n\}.
}
$$

The full profile is used for the inverse machine because it also contains \(n=\gcd(n,0)\).

---

# 6. Inverse machine: recover the prime divisors

Let

$$
\mathcal D(n)
=
\{\gcd(n,k):0\le k<n\}
=
\{d:d\mid n\}.
$$

The distinct prime divisors are precisely the minimal non-unit elements of this divisor lattice under divisibility:

$$
\boxed{
\mathcal P(n)
=
\left\{
d\in\mathcal D(n):
d>1,\;
\nexists e\in\mathcal D(n)
\text{ with }
1<e<d,\ e\mid d
\right\}.
}
$$

If

$$
\mathcal P(n)=\{p_1,\ldots,p_r\},
$$

then these are exactly the distinct prime factors of \(n\).

No candidate-prime search is required.

---

# 7. Inverse machine: recover the exponents

Write

$$
\boxed{
n=\prod_{i=1}^r p_i^{e_i}.
}
$$

The cleanest way to recover \(e_i\) from the divisor lattice is through prime-power depth.

Define

$$
\boxed{
T_m(n)
=
\{p\in\mathcal P(n):p^m\in\mathcal D(n)\},
\qquad m\ge1.
}
$$

Since

$$
p^m\in\mathcal D(n)
\iff
p^m\mid n,
$$

we have

$$
\boxed{
T_m(n)
=
\{p\in\mathcal P(n):p^m\mid n\}.
}
$$

The sets form a nested filtration:

$$
T_1(n)\supseteq T_2(n)\supseteq T_3(n)\supseteq\cdots.
$$

For each prime \(p_i\),

$$
\boxed{
e_i
=
\max\{m:p_i\in T_m(n)\}
=
\max\{m:p_i^m\in\mathcal D(n)\}.
}
$$

A prime disappears from the filtration exactly at the level immediately above its exponent.

Therefore

$$
\boxed{
n=\prod_{i=1}^r p_i^{e_i}.
}
$$

This recovers both the distinct primes and their multiplicities.

Equivalently,

$$
\boxed{
e_i
=
\max_{0\le k<n}
v_{p_i}\!\left(\gcd(n,k)\right),
}
$$

with \(k=0\) providing the full value \(v_{p_i}(n)\).

The divisor-depth formulation is the cleaner inverse construction because it requires only membership of prime powers in the divisor lattice.

---

# 8. Complete inverse theorem

The complete inverse machine is therefore

$$
\boxed{
B_n
\overset{\operatorname{Tr}}{\longrightarrow}
G_n
\longrightarrow
\mathcal D(n)
\longrightarrow
\mathcal P(n)
\longrightarrow
T_m(n)
\longrightarrow
\{p_i^{e_i}\}.
}
$$

Explicitly,

$$
\boxed{
\begin{aligned}
\operatorname{Tr}(B_{k+1})
   &=\gcd(n,k),\\[2mm]
\mathcal D(n)
   &=\{\gcd(n,k):0\le k<n\},\\[2mm]
\mathcal P(n)
   &=\text{minimal non-unit elements of }\mathcal D(n),\\[2mm]
T_m(n)
   &=\{p\in\mathcal P(n):p^m\in\mathcal D(n)\},\\[2mm]
e_i
   &=\max\{m:p_i^m\in\mathcal D(n)\},\\[2mm]
n
   &=\prod_i p_i^{e_i}.
\end{aligned}
}
$$

Thus the **same intrinsic gcd profile** simultaneously provides the forward invariant \(K(n)\) and the inverse factorization.

---

# 9. Logarithmic coordinates

Only after the inverse factorization has been established do we define the full coordinate system.

Let

$$
\boxed{
n=\prod_{i=1}^{\omega(n)}p_i^{e_i},
\qquad
\Omega(n)=\sum_i e_i.
}
$$

Define

$$
\boxed{
M_1(n)
=
\sum_i e_i\ln p_i
=
\ln n.
}
$$

Thus

$$
\boxed{M_1(n)=\ln n}
$$

exactly by construction.

The second logarithmic moment is

$$
\boxed{
M_2(n)
=
\sum_i e_i(\ln p_i)^2.
}
$$

Unlike \(M_1\), \(M_2\) requires the recovered prime/exponent data. It is therefore computed **after** the inverse machine.

For a prime \(p\),

$$
M_2(p)
=
(\ln p)^2
=
(M_1(p))^2.
$$

By Cauchy–Schwarz,

$$
\boxed{
M_2(n)\ge
\frac{M_1(n)^2}{\Omega(n)}.
}
$$

Also,

$$
\boxed{
M_2(n)\le M_1(n)^2,
}
$$

with equality exactly when

$$
\boxed{\Omega(n)=1,}
$$

i.e. exactly when \(n\) is prime.

Thus \(M_2\) contains genuine factorization information that is absent from \(M_1\).

---

# 10. Final arithmetic coordinate

The final three-dimensional coordinate is

$$
\boxed{
\Phi(n)
=
\left(
M_1(n),K(n),M_2(n)
\right)
}
$$

or explicitly,

$$
\boxed{
\Phi(n)
=
\left(
\ln n,\,
K(n),\,
\sum_i e_i(\ln p_i)^2
\right).
}
$$

The coordinates have distinct roles:

$$
\boxed{
\begin{array}{ccl}
M_1&=&\text{total logarithmic scale},\\
K&=&\text{gcd/spectral arithmetic curvature},\\
M_2&=&\text{factorization-weighted logarithmic second moment}.
\end{array}
}
$$

The ordering \((M_1,K,M_2)\) keeps the natural two-dimensional \((\ln n,K)\) geometry as the \(xy\)-projection while adding \(M_2\) as the third arithmetic coordinate.

---

# 11. Reference machine

The mathematically exact reference implementation is therefore:

### Forward \(K\)-machine

```text
INPUT: n > 1

for k = 0,...,n-1:
    g[k] = gcd(n,k)

K = sum((g[k]-1)^2)/(n-1)^2 - 1
```

### Inverse factorization machine

```text
D = { gcd(n,k) : 0 <= k < n }       # complete divisor set

P = minimal non-unit elements of D  # distinct prime divisors

for p in P:
    m = 1
    while p^m in D:
        m = m + 1
    e[p] = m - 1

return product(p^e[p] for p in P)
```

### Coordinate construction

```text
M1 = sum(e[p] * ln(p) for p in P)          # exactly ln(n)
M2 = sum(e[p] * ln(p)^2 for p in P)

return (M1, K, M2)
```

The input is solely \(n\). Factorization is not supplied to the forward calculation or to the inverse extraction.

The naïve reference machine is a statement of **exact mathematical construction**, not of computational optimality: constructing the full gcd profile requires \(O(n)\) gcd evaluations.

---

# 12. Scope of the inverse claim

The established inverse is the inversion of the **labelled gcd profile** $G_n$. The chain

$$
B_n \overset{\operatorname{Tr}}{\longrightarrow} G_n \longrightarrow \operatorname{Div}(n) \longrightarrow \{p_i^{e_i}\}
$$

is exact, and §11 states it as an exact construction on the input $n$ alone: no factorization is supplied, and neither branch uses one. Its cost is $O(n)$ gcd evaluations, not trial division. The machine is a statement of exact construction, not of computational optimality.

This does **not** establish that the **unlabelled spectrum** of $B_n$ alone determines $n$. That is a separate spectral-injectivity question and it is still open; it is treated in `notebooks/inversion_and_strata/inversion_and_strata.ipynb` §4.3, on which nothing here depends.
