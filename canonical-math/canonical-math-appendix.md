# Closed forms and certificates

Appended to [canonical-math.md](canonical-math.md). Statements about $K(n)$ on special
classes of $n$. They are not part of the pipeline of §1–§12 and are not needed by it.

## A.1 Multiplicative \(K\)-structure

For a product of two distinct primes

$$
n=pq,\qquad p\ne q,
$$

$$
\boxed{
K(pq)
=
\frac{
(p-1)(q-1)(p+q-2)
}{
(pq-1)^2
}.
}
$$

Thus products of two distinct primes form an explicit two-parameter \(K\)-surface.

For fixed \(p\),

$$
\boxed{
H_p(q)
=
\frac{
(p-1)(q-1)(p+q-2)
}{
(pq-1)^2
}.
}
$$

The surface \(H_p\) is invertible on the stratum, and the inverse is elementary. Let
\(K=a/b\) in lowest terms and set

$$
u=p-1,\qquad v=q-1,\qquad s=u+v,\qquad m=uv.
$$

Then

$$
b\,ms=a\,(m+s)^{2}
$$

is quadratic in \(m\):

$$
\boxed{
a m^{2}+(2a-b)\,ms+a s^{2}=0,
\qquad
\operatorname{disc}_{m}=s^{2}\,b(b-4a).
}
$$

Since \(m/s\in\mathbb{Q}\), a semiprime solution exists **only if \(b(b-4a)\) is a perfect
square**; otherwise the stratum is empty over that value. When it is, put

$$
\lambda=\frac{(b-2a)\pm\sqrt{b(b-4a)}}{2a}.
$$

Then \(m=\lambda s\), hence

$$
\boxed{
(u-\lambda)(v-\lambda)=\lambda^{2}.
}
$$

Writing \(\lambda=L/M\) in lowest terms, the fibre over a fixed \(K\) is therefore exactly

$$
\boxed{
\bigl\{\,pq:\ p\ne q\ \mathrm{prime},\ K(pq)=K\,\bigr\}
=
\bigl\{\,pq:\ (Mu-L)(Mv-L)=L^{2}\,\bigr\},
}
$$

the factor pairs of a fixed constant. The fibre is therefore finite for every rational
\(K\), and is determined with no bound on \(n\).

The diagonal \(p=q\) is excluded throughout: substituting \(q=p\) into \(H_p\) returns
\(2K(p^{2})\), not \(K(p^{2})\).

For a prime square,

$$
\boxed{
K(p^2)=\frac{p-1}{(p+1)^2}.
}
$$

These give explicit arithmetic strata within the \(K\)-geometry.

## A.2 Prime-square certificate

The same \(K\)-construction gives an exact primality boundary.

For every \(n>1\),

$$
\boxed{
K(n^2)\ge
\frac{n-1}{(n+1)^2}.
}
$$

Equality holds exactly for primes:

$$
\boxed{
K(n^2)
=
\frac{n-1}{(n+1)^2}
\iff
n\text{ is prime}.
}
$$

Define

$$
\boxed{
D(n)
=
K(n^2)-\frac{n-1}{(n+1)^2}.
}
$$

Then

$$
\boxed{
D(n)=0\iff n\text{ prime},
\qquad
D(n)>0\iff n\text{ composite}.
}
$$

The bound follows from the \(n\) positions

$$
k=jn,\qquad 0\le j<n,
$$

for which

$$
\gcd(n^2,jn)=n\gcd(n,j).
$$

Equality requires

$$
\gcd(n,j)=1
\qquad(1\le j<n),
$$

which is equivalent to primality.
