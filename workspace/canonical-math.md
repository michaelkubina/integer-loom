# The gcd defect K(n): a normalized gcd-sum and an exploratory coordinate for the integers

**Author:** Michael Kubina · **ORCID:** [0000-0002-4254-268X](https://orcid.org/0000-0002-4254-268X) · **Date:** 8 October 2026 · **License:** CC BY 4.0

**Keywords:** gcd defect, gcd-sum, Pillai arithmetic function, divisor lattice, modular multiplication, integer coordinate

**Contribution.** This note defines the gcd defect $K(n)$, a normalized gcd-sum that arises from the traces of modular multiplication maps. It proves exact formulas for $K(n)$, and it introduces the exploratory coordinate $\Phi(n)=(M_1(n),K(n),M_2(n))$ together with an open-source viewer that plots it (§6). The gcd-sum identities underneath are classical and are cited as such; no novelty is claimed for them.

**AI use.** The text, proofs and computations of this note were written by an AI (Claude, Anthropic), working from directions given by the author in a human-in-the-loop workflow. The author is a hobbyist without formal training in mathematics. He chose the direction, decided what to keep, and reviewed and checked the results, but did not write the text or the proofs himself. The mathematics has not been reviewed by a professional mathematician. All statements are elementary and can be checked by hand, errors are possible, and corrections are welcome. The viewer software was developed in the same AI-assisted workflow [author: confirm or edit this sentence].

## Abstract

For an integer $n>1$ let $B_a$ be the map $x\mapsto ax \bmod n$ on $\mathbb Z/n\mathbb Z$. Counting fixed points gives $\operatorname{Tr}(B_{k+1})=\gcd(n,k)$, so the traces of the family form the gcd profile $G_n=(\gcd(n,0),\dots,\gcd(n,n-1))$. The gcd defect $K(n)$ is the squared deviation of $G_n$ from the all-ones profile, normalized so that primes give $0$. We prove that $K(n)=0$ exactly for primes, and we give a Pillai-type closed form, a decomposition of $G_n$ into periodic combs, exact values for $p^2$ and $pq$, an upper bound, and a limit along $n=mq$ as the prime $q$ grows. With the logarithmic moments $M_1=\ln n$ and $M_2=\sum_i e_i(\ln p_i)^2$ we define the coordinate $\Phi(n)=(M_1,K,M_2)$, shown in a 3D viewer for 99,999 integers starting at $n=2$. The construction is not a primality test or a factoring method.

## 1. Setting

Throughout, $n>1$ is an integer ($K$ divides by $(n-1)^2$, so $n=1$ is excluded). For $a\in\mathbb Z/n\mathbb Z$ let $B_a$ be the linear map on the basis $|0\rangle,\dots,|n-1\rangle$ given by
$$
B_a|x\rangle=|ax \bmod n\rangle ,
$$
and let $\mathcal B_n=\{B_a : a\in\mathbb Z/n\mathbb Z\}$. As a matrix, $B_a$ has exactly one entry $1$ in each column. It is a permutation matrix iff $\gcd(a,n)=1$ and is never invertible otherwise. The ket notation only labels basis vectors; no unitarity or quantum structure is meant. $\varphi$ is Euler's function.

## 2. The gcd profile and the defect $K(n)$

**Proposition 2.1 (trace identity).** For $a\in\mathbb Z/n\mathbb Z$,
$$
\operatorname{Tr}(B_a)=\gcd(a-1,n),\qquad \gcd(0,n)=n .
$$

*Proof.* The trace counts the $x$ with $ax\equiv x$, i.e. $(a-1)x\equiv 0 \pmod n$. With $g=\gcd(a-1,n)$, this is equivalent to $x\equiv 0 \pmod{n/g}$, which has exactly $g$ solutions modulo $n$. $\blacksquare$

Putting $a=k+1$ gives $\operatorname{Tr}(B_{k+1})=\gcd(n,k)$ for $0\le k<n$. So the labelled traces of $\mathcal B_n$ are the gcd profile $G_n$.

**Definition 2.2.** The *gcd defect* is
$$
K(n)=\frac{S(n)}{(n-1)^2}-1,\qquad S(n)=\sum_{k=0}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2 .
$$

The $k=0$ term of $S(n)$ equals $(n-1)^2$, so
$$
K(n)=\frac{1}{(n-1)^2}\sum_{k=1}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2\ \ge 0 .
$$
$K$ compares $G_n$ with the profile of a prime of the same size, whose only entry above $1$ is the one at $k=0$. (We use "defect" and not "curvature": no geometric meaning is established.)

**Proposition 2.3 (divisor form).**
$$
S(n)=\sum_{d\mid n}\varphi(n/d)\,(d-1)^2 .
$$

*Proof.* Exactly $\varphi(n/d)$ indices $0\le k<n$ have $\gcd(n,k)=d$: for $d=n$ only $k=0$ qualifies, and for $d<n$ write $k=dj$ with $0<j<n/d$, where $\gcd(n,dj)=d$ iff $\gcd(n/d,j)=1$. Group the terms of $S(n)$ by this value. $\blacksquare$

This is the classical Pillai–Cesàro grouping $\sum_k f(\gcd(n,k))=\sum_{d\mid n}f(d)\,\varphi(n/d)$ [1–4].

**Proposition 2.4 (Pillai form).** Let $P_s(n)=\sum_{d\mid n}d^s\varphi(n/d)=\sum_{k=1}^{n}\gcd(n,k)^s$. Then
$$
S(n)=P_2(n)-2P_1(n)+n .
$$
Each $P_s$ is multiplicative, and for a prime power $p^e$ ($e\ge1$)
$$
P_1(p^e)=(e+1)p^e-e\,p^{e-1},\qquad P_2(p^e)=p^{2e}+p^{2e-1}-p^{e-1}.
$$

*Proof.* Expand $(d-1)^2=d^2-2d+1$ in Proposition 2.3 and use $\sum_{d\mid n}\varphi(n/d)=n$. $P_s$ is the Dirichlet convolution of $d\mapsto d^s$ and $\varphi$, hence multiplicative. For a prime power,
$$
P_s(p^e)=p^{es}+\sum_{j=0}^{e-1}p^{js}\,p^{e-j-1}(p-1).
$$
For $s=1$ every summand is $p^{e-1}(p-1)$. For $s=2$ the sum is $(p-1)p^{e-1}\sum_{j<e}p^j=p^{e-1}(p^e-1)$. $\blacksquare$

Given the factorization of $n$, $K(n)$ is therefore computable in time polynomial in $\log n$. Without it, the definition needs $n$ gcd evaluations.

**Theorem 2.5 (prime floor).** $K(n)=0$ if and only if $n$ is prime.

*Proof.* If $n=p$ is prime, $\gcd(p,k)=1$ for $1\le k<p$, so every term of the sum above vanishes. If $n$ is composite, pick a divisor $d$ with $1<d<n$; the index $k=d$ gives $\gcd(n,d)=d$, so $K(n)\ge (d-1)^2/(n-1)^2>0$. $\blacksquare$

## 3. Comb decomposition: the spectral analogy made exact

**Proposition 3.1.** For $0\le k<n$,
$$
\gcd(n,k)=\sum_{d\mid n}\varphi(d)\,\mathbf 1[d\mid k].
$$

*Proof.* The divisors of $\gcd(n,k)$ are the common divisors of $n$ and $k$, and $\sum_{d\mid m}\varphi(d)=m$. $\blacksquare$

So $G_n$ is a sum of periodic combs: for each $d\mid n$, spikes of height $\varphi(d)$ at the multiples of $d$. The term $d=1$ is the constant baseline $1$, which the defect removes. For a prime $p$ the only other comb is $d=p$, a single spike of height $p-1$ at $k=0$. Composite $n$ adds combs of shorter period, which are the "lines" of this decomposition. In this sense $K$ measures the energy of the periodic components beyond the baseline, as an analogy with a frequency spectrum. The precise statement is:

**Proposition 3.2.**
$$
S(n)=n\sum_{\substack{d,e\mid n\\ d,e>1}}\frac{\varphi(d)\,\varphi(e)}{\operatorname{lcm}(d,e)} .
$$

*Proof.* By Proposition 3.1, $\gcd(n,k)-1=\sum_{d\mid n,\,d>1}\varphi(d)\,\mathbf 1[d\mid k]$. Square and sum over $0\le k<n$: the number of $k$ with $d\mid k$ and $e\mid k$ is $n/\operatorname{lcm}(d,e)$, because $\operatorname{lcm}(d,e)$ divides $n$. $\blacksquare$

(Check: for $n=4$ the double sum equals $5/2$, so $S(4)=10$; for $n=6$ it equals $31/6$, so $S(6)=31$.) No Fourier-analytic claim beyond Propositions 3.1 and 3.2 is made.

## 4. Exact behaviour of $K$

Put $m=n/d$ in Proposition 2.3. The term $m=1$ ($d=n$) equals $(n-1)^2$ and cancels the $-1$ in $K$, which leaves
$$
K(n)=\sum_{m\mid n,\ m>1}\frac{\varphi(m)\,(n-m)^2}{m^2\,(n-1)^2}.
$$

**Proposition 4.1 (upper bound).** Since $(n-m)/(n-1)\le 1$, each term is at most $\varphi(m)/m^2$, so
$$
K(n)\le\sum_{m\mid n,\ m>1}\frac{\varphi(m)}{m^2}=\prod_{p^e\,\Vert\,n}\Bigl(1+\frac{1-p^{-e}}{p}\Bigr)-1 .
$$

The product form follows from multiplicativity and $\sum_{j=0}^{e}\varphi(p^j)/p^{2j}=1+(1-p^{-e})/p$. So $K$ is governed mainly by the small prime factors of $n$.

**Proposition 4.2 (exact values).** For primes $p\neq q$:
$$
K(p^2)=\frac{p-1}{(p+1)^2},\qquad K(pq)=\frac{(p-1)(q-1)(p+q-2)}{(pq-1)^2}.
$$

*Proof.* For $n=p^2$ only $m=p$ contributes:
$$
\frac{(p-1)(p^2-p)^2}{p^2(p^2-1)^2}=\frac{p-1}{(p+1)^2}.
$$
For $n=pq$ the terms $m=p$ and $m=q$ give $(p-1)(q-1)^2+(q-1)(p-1)^2=(p-1)(q-1)(p+q-2)$ over $(pq-1)^2$. $\blacksquare$

For large $p,q$ this is about $1/p+1/q$. For example, $K(10007\cdot 10009)\approx 2.0\times10^{-4}$.

**Proposition 4.3 (fibre limit).** Fix $m\ge1$ and let $q$ run over primes not dividing $m$. Then
$$
K(mq)\longrightarrow\sum_{d\mid m,\ d>1}\frac{\varphi(d)}{d^{2}}\qquad(q\to\infty).
$$

*Proof.* The divisors of $mq$ larger than $1$ are $d$ ($d\mid m$, $d>1$) and $dq$ ($d\mid m$). The term for $d$ is
$$
\frac{\varphi(d)(mq-d)^2}{d^2(mq-1)^2}\longrightarrow\frac{\varphi(d)}{d^2}.
$$
The term for $dq$ equals
$$
\frac{\varphi(d)(q-1)(m-d)^2}{d^2(mq-1)^2},
$$
which is $O(1/q)$ and tends to $0$. $\blacksquare$

So the numbers $mq$ with a fixed small part $m$ approach one horizontal line in the $(\ln n,K)$ plane. For example, $K(30q)\to 0.7722\ldots$ (the product $1.25\cdot\tfrac{11}{9}\cdot1.16-1$). We call these sequences *fibres*.

**Remark 4.4.** "$K(n)=0$ iff $n$ is prime" is exact but is not a robust numerical detector, since composites with only large prime factors have small $K$. Evaluating $K$ from its definition also costs $n$ gcds, so $K$ is not a practical primality test.

## 5. The coordinate $\Phi(n)$

Write $n=\prod_i p_i^{e_i}$ and $\Omega(n)=\sum_i e_i$. Define
$$
M_1(n)=\sum_i e_i\ln p_i=\ln n,\qquad M_2(n)=\sum_i e_i(\ln p_i)^2 .
$$
The coordinate is
$$
\Phi(n)=\bigl(M_1(n),\,K(n),\,M_2(n)\bigr).
$$

$M_1$ is computed from $n$ without factoring, $K$ from the gcd profile, and $M_2$ needs the prime factorization.

**Proposition 5.1.** (a) $M_1^2/\Omega\le M_2$, with equality iff $n$ is a prime power. (b) $M_2\le M_1^2$, with equality iff $n$ is prime.

*Proof.* (a) Cauchy–Schwarz gives
$$
\Bigl(\sum_i e_i\ln p_i\Bigr)^2\le\Bigl(\sum_i e_i\Bigr)\Bigl(\sum_i e_i(\ln p_i)^2\Bigr),
$$
with equality iff all $\ln p_i$ are equal, i.e. one prime. (b) Expand
$$
M_1^2=\sum_i e_i^2(\ln p_i)^2+2\sum_{i<j}e_ie_j\ln p_i\ln p_j .
$$
Since $e_i^2\ge e_i$ and the cross terms are $\ge0$, $M_1^2\ge M_2$. Equality forces a single prime (no cross terms) with $e=1$. $\blacksquare$

$\Phi$ is injective only trivially, because $M_1=\ln n$ already determines $n$. Its purpose is to package the gcd defect with the two logarithmic moments as a coordinate for visual exploration. No theorem about the image of $\Phi$ is claimed.

## 6. The viewer

An open-source viewer, K(n) Explorer, plots $\Phi(n)$ for 99,999 integers starting at $n=2$. Repository and DOI: TBD. The axes can be reassigned among the coordinates. For a selected point the viewer reads out $n$, its prime-power factorization (labelled "fibre $F(n)$"), $K(n)$ as an exact fraction, $M_1$, $M_2$, $\Omega$, $\omega$ and the standard functions $\tau$, $\varphi$, $\sigma$ and $\operatorname{rad}(n)$.

![**Figure 1.** K(n) Explorer, showing $\Phi(n)$ with $x=M_1=\ln n$, $y=K(n)$, $z=M_2$ and colour $=\Omega(n)$, for 99,999 integers starting at $n=2$. Over this range the viewer reports $M_1\in[0.693,\,11.51]$, $K\in[0,\,1.682]$ and $M_2\in[0.4805,\,132.5]$. The selected point is $n=53838=2\cdot3^3\cdot997$, with $K=1891611746/2898422569\approx0.6526$, $M_1\approx10.894$, $M_2\approx51.777$, $\Omega=5$ and $\omega=3$.](figure1.png)

**Observation (empirical).** In this view the points do not fill space uniformly. They form elongated, nearly straight streaks. This is an observation from the picture only. The note proves statements about $K$ along sequences $n=mq$ (Proposition 4.3) and does not analyse the geometry of the full 3D point cloud.

## 7. Worked examples

**$n=12$.** $G_{12}=(12,1,2,3,4,1,6,1,4,3,2,1)$, so
$$
S(12)=121+1+4+9+25+9+4+1=174,\qquad K(12)=\frac{174}{121}-1=\frac{53}{121}\approx0.4380 .
$$
The divisor form gives $121+2+8+18+25=174$. The Pillai form gives $P_1(12)=P_1(4)P_1(3)=8\cdot5=40$ and $P_2(12)=P_2(4)P_2(3)=22\cdot11=242$, so $S=242-80+12=174$. Other small values: $K(4)=1/9$, $K(6)=6/25$, $K(9)=1/8$, $K(15)=12/49$.

**$n=53838=2\cdot3^3\cdot997$** (the point selected in Figure 1). By Proposition 2.4:

- $P_1=3\cdot81\cdot1993=484\,299$
- $P_2=5\cdot963\cdot995\,005=4\,790\,949\,075$
- $S=4\,790\,949\,075-2\cdot484\,299+53\,838=4\,790\,034\,315$
- $(n-1)^2=53837^2=2\,898\,422\,569$

Hence
$$
K=\frac{S-(n-1)^2}{(n-1)^2}=\frac{1\,891\,611\,746}{2\,898\,422\,569}\approx0.65263 .
$$
This agrees with the exact fraction displayed by the viewer, and it lies below the bound of Proposition 4.1, which gives $0.6529$.

## 8. Remark: the profile determines the factorization (brute force)

The set of values of $G_n$ is exactly the set of divisors of $n$: every $\gcd(n,k)$ divides $n$; conversely a divisor $d<n$ occurs at $k=d$, and $n$ occurs at $k=0$. The prime divisors are the minimal elements greater than $1$ under divisibility, because a composite divisor $d$ has a divisor $e$ with $1<e<d$, and $e\mid n$. The exponent of $p$ is the largest $m$ with $p^m$ in the set.

This is bookkeeping once the divisor set is known, since $n$ itself is the entry at $k=0$. All the work is in producing the set, which costs $n$ gcd evaluations. The smallest $k\ge2$ with $\gcd(n,k)>1$ is already the smallest prime factor of $n$, so the procedure is trial division with extra steps. Its cost is exponential in the bit length of $n$. It is recorded only because it uses the same data as $K$, and it is not a factoring method.

## 9. Scope and status of claims

- The gcd-sum identities (Propositions 2.3 and 2.4) are classical [1–4]. No novelty is claimed for them.
- What this note offers is the definition and normalization of $K(n)$, its trace interpretation, the comb and energy form (Propositions 3.1 and 3.2), the exact formulas of §4, the coordinate $\Phi$, and the viewer.
- A systematic literature search for this exact normalization has not been carried out, and a prior appearance is possible.
- The note makes no claim about primality testing, factoring, or the global geometry of the point cloud in §6.

## References

1. S. S. Pillai, On an arithmetic function, *Journal of the Annamalai University*, II (1933), 242–248.
2. Kevin A. Broughan, The gcd-sum function, *Journal of Integer Sequences* 4 (2001), Article 01.2.2.
3. László Tóth, A survey of gcd-sum functions, *Journal of Integer Sequences* 13 (2010), Article 10.8.1.
4. E. Cesàro, Étude moyenne du plus grand commun diviseur de deux nombres, *Annali di Matematica Pura ed Applicata* (2) 13 (1885), 233–268.