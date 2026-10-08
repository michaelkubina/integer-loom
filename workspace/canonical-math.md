# The gcd defect K(n): a normalized gcd-sum and an exploratory coordinate for the integers

Oct 8, 2026 · @Michael

**Author:** Michael Kubina · **ORCID:** 0000-0002-4254-268X · **License:** CC BY 4.0

**Keywords:** gcd defect, gcd-sum, Pillai arithmetic function, divisor lattice, modular multiplication, integer coordinate

**Contribution.** This note defines the gcd defect K(n), a normalized gcd-sum that arises from the traces of modular multiplication maps. It proves exact formulas for K(n), and it introduces the exploratory coordinate Φ(n) = (M₁(n), K(n), M₂(n)) together with an open-source viewer that plots it (§6). The gcd-sum identities underneath are classical and are cited as such; no novelty is claimed for them.

**AI use.** The text, proofs and computations of this note were written by an AI (Claude, Anthropic), working from directions given by the author in a human-in-the-loop workflow. The author is a hobbyist without formal training in mathematics. He chose the direction, decided what to keep, and reviewed and checked the results, but did not write the text or the proofs himself. The mathematics has not been reviewed by a professional mathematician. All statements are elementary and can be checked by hand, errors are possible, and corrections are welcome. The viewer software was developed in the same AI-assisted workflow \[author: confirm or edit this sentence\].

## Abstract

For an integer n > 1 let B\_a be the map x ↦ ax mod n on Z/nZ. Counting fixed points gives Tr(B\_{k+1}) = gcd(n,k), so the traces of the family form the gcd profile G\_n = (gcd(n,0), …, gcd(n,n−1)). The gcd defect K(n) is the squared deviation of G\_n from the all-ones profile, normalized so that primes give 0. We prove that K(n) = 0 exactly for primes, and we give a Pillai-type closed form, a decomposition of G\_n into periodic combs, exact values for p² and pq, an upper bound, and a limit along n = mq as the prime q grows. With the logarithmic moments M₁ = ln n and M₂ = Σ eᵢ(ln pᵢ)² we define the coordinate Φ(n) = (M₁, K, M₂), shown in a 3D viewer for 99,999 integers starting at n = 2. The construction is not a primality test or a factoring method.

## 1. Setting

Throughout, n > 1 is an integer (K divides by (n−1)², so n = 1 is excluded). For a ∈ Z/nZ let B\_a be the linear map on the basis |0⟩, …, |n−1⟩ given by B\_a|x⟩ = |ax mod n⟩, and let B\_n = {B\_a : a ∈ Z/nZ}. As a matrix, B\_a has exactly one entry 1 in each column. It is a permutation matrix iff gcd(a,n) = 1 and is never invertible otherwise. The ket notation only labels basis vectors; no unitarity or quantum structure is meant. φ is Euler’s function.

## 2. The gcd profile and the defect K(n)

**Proposition 2.1 (trace identity).** For a ∈ Z/nZ, Tr(B\_a) = gcd(a−1, n), with gcd(0,n) = n.

*Proof.* The trace counts the x with ax ≡ x, i.e. (a−1)x ≡ 0 (mod n). With g = gcd(a−1,n), this is equivalent to x ≡ 0 (mod n/g), which has exactly g solutions modulo n. ∎

Putting a = k+1 gives Tr(B\_{k+1}) = gcd(n,k) for 0 ≤ k < n. So the labelled traces of B\_n are the gcd profile G\_n.

**Definition 2.2.** The gcd defect is

```latex
K(n)=\frac{S(n)}{(n-1)^2}-1,\qquad S(n)=\sum_{k=0}^{n-1}\bigl(\gcd(n,k)-1\bigr)^2 .
```

The k = 0 term of S(n) equals (n−1)², so K(n) = (n−1)⁻² Σ\_{k=1}^{n−1} (gcd(n,k) − 1)² ≥ 0. K compares G\_n with the profile of a prime of the same size, whose only entry above 1 is the one at k = 0. (We use “defect” and not “curvature”: no geometric meaning is established.)

**Proposition 2.3 (divisor form).**

```latex
S(n)=\sum_{d\mid n}\varphi(n/d)\,(d-1)^2 .
```

*Proof.* Exactly φ(n/d) indices 0 ≤ k < n have gcd(n,k) = d: for d = n only k = 0 qualifies, and for d < n write k = dj with 0 < j < n/d, where gcd(n,dj) = d iff gcd(n/d, j) = 1. Group the terms of S(n) by this value. ∎

This is the classical Pillai–Cesàro grouping Σ\_k f(gcd(n,k)) = Σ\_{d|n} f(d) φ(n/d) \[1–4\].

**Proposition 2.4 (Pillai form).** Let P\_s(n) = Σ\_{d|n} d^s φ(n/d) = Σ\_{k=1}^{n} gcd(n,k)^s. Then S(n) = P₂(n) − 2P₁(n) + n. Each P\_s is multiplicative, and for a prime power p^e (e ≥ 1)

P₁(p^e) = (e+1)p^e − e·p^{e−1},  P₂(p^e) = p^{2e} + p^{2e−1} − p^{e−1}.

*Proof.* Expand (d−1)² = d² − 2d + 1 in Proposition 2.3 and use Σ\_{d|n} φ(n/d) = n. P\_s is the Dirichlet convolution of d ↦ d^s and φ, hence multiplicative. For a prime power, P\_s(p^e) = p^{es} + Σ\_{j=0}^{e−1} p^{js}·p^{e−j−1}(p−1). For s = 1 every summand is p^{e−1}(p−1); for s = 2 the sum is (p−1)p^{e−1} Σ\_{j\<e} p^j = p^{e−1}(p^e − 1). ∎

Given the factorization of n, K(n) is therefore computable in time polynomial in log n. Without it, the definition needs n gcd evaluations.

**Theorem 2.5 (prime floor).** K(n) = 0 if and only if n is prime.

*Proof.* If n = p is prime, gcd(p,k) = 1 for 1 ≤ k < p, so every term of the sum above vanishes. If n is composite, pick a divisor d with 1 < d < n; the index k = d gives gcd(n,d) = d, so K(n) ≥ (d−1)²/(n−1)² > 0. ∎

## 3. Comb decomposition: the spectral analogy made exact

**Proposition 3.1.** For 0 ≤ k < n,

```latex
\gcd(n,k)=\sum_{d\mid n}\varphi(d)\,\mathbf 1[d\mid k].
```

*Proof.* The divisors of gcd(n,k) are the common divisors of n and k, and Σ\_{d|m} φ(d) = m. ∎

So G\_n is a sum of periodic combs: for each d | n, spikes of height φ(d) at the multiples of d. The term d = 1 is the constant baseline 1, which the defect removes. For a prime p the only other comb is d = p, a single spike of height p−1 at k = 0. Composite n adds combs of shorter period, which are the “lines” of this decomposition. In this sense K measures the energy of the periodic components beyond the baseline, as an analogy with a frequency spectrum. The precise statement is:

**Proposition 3.2.**

```latex
S(n)=n\sum_{\substack{d,e\mid n\\ d,e>1}}\frac{\varphi(d)\,\varphi(e)}{\operatorname{lcm}(d,e)} .
```

*Proof.* By Proposition 3.1, gcd(n,k) − 1 = Σ\_{d|n, d>1} φ(d)·1\[d|k\]. Square and sum over 0 ≤ k < n: the number of k with d | k and e | k is n/lcm(d,e), because lcm(d,e) divides n. ∎

(Check: for n = 4 the double sum equals 5/2, so S(4) = 10; for n = 6 it equals 31/6, so S(6) = 31.) No Fourier-analytic claim beyond Propositions 3.1 and 3.2 is made.

## 4. Exact behaviour of K

Put m = n/d in Proposition 2.3. The term m = 1 (d = n) equals (n−1)² and cancels the −1 in K, which leaves

```latex
K(n)=\sum_{m\mid n,\ m>1}\frac{\varphi(m)\,(n-m)^2}{m^2\,(n-1)^2}.
```

**Proposition 4.1 (upper bound).** Since (n−m)/(n−1) ≤ 1, each term is at most φ(m)/m², so

K(n) ≤ Σ\_{m|n, m>1} φ(m)/m² = Π\_{p^e ∥ n} (1 + (1 − p^{−e})/p) − 1.

The product form follows from multiplicativity and Σ\_{j=0}^{e} φ(p^j)/p^{2j} = 1 + (1−p^{−e})/p. So K is governed mainly by the small prime factors of n.

**Proposition 4.2 (exact values).** For primes p ≠ q:

```latex
K(p^2)=\frac{p-1}{(p+1)^2},\qquad K(pq)=\frac{(p-1)(q-1)(p+q-2)}{(pq-1)^2}.
```

*Proof.* For n = p² only m = p contributes: (p−1)(p²−p)²/(p²(p²−1)²) = (p−1)/(p+1)². For n = pq the terms m = p and m = q give (p−1)(q−1)² + (q−1)(p−1)² = (p−1)(q−1)(p+q−2) over (pq−1)². ∎

For large p, q this is about 1/p + 1/q. For example K(10007·10009) ≈ 2.0×10⁻⁴.

**Proposition 4.3 (fibre limit).** Fix m ≥ 1 and let q run over primes not dividing m. Then

```latex
K(mq)\longrightarrow\sum_{d\mid m,\ d>1}\frac{\varphi(d)}{d^{2}}\qquad(q\to\infty).
```

*Proof.* The divisors of mq larger than 1 are d (d | m, d > 1) and dq (d | m). The term for d is φ(d)(mq−d)²/(d²(mq−1)²) → φ(d)/d². The term for dq equals φ(d)(q−1)(m−d)²/(d²(mq−1)²), which is O(1/q) and tends to 0. ∎

So the numbers mq with a fixed small part m approach one horizontal line in the (ln n, K) plane. For example K(30q) → 0.7722… (the product 1.25·(11/9)·1.16 − 1). We call these sequences fibres.

**Remark 4.4.** “K(n) = 0 iff n is prime” is exact but is not a robust numerical detector, since composites with only large prime factors have small K. Evaluating K from its definition also costs n gcds, so K is not a practical primality test.

## 5. The coordinate Φ(n)

Write n = Π pᵢ^{eᵢ} and Ω(n) = Σ eᵢ. Define M₁(n) = Σ eᵢ ln pᵢ = ln n and M₂(n) = Σ eᵢ (ln pᵢ)². The coordinate is

Φ(n) = (M₁(n), K(n), M₂(n)).

M₁ is computed from n without factoring, K from the gcd profile, and M₂ needs the prime factorization.

**Proposition 5.1.** (a) M₁²/Ω ≤ M₂, with equality iff n is a prime power. (b) M₂ ≤ M₁², with equality iff n is prime.

*Proof.* (a) Cauchy–Schwarz gives (Σ eᵢ ln pᵢ)² ≤ (Σ eᵢ)(Σ eᵢ (ln pᵢ)²), with equality iff all ln pᵢ are equal, i.e. one prime. (b) M₁² = Σ eᵢ²(ln pᵢ)² + 2Σ\_{i\<j} eᵢeⱼ ln pᵢ ln pⱼ. Since eᵢ² ≥ eᵢ and the cross terms are ≥ 0, M₁² ≥ M₂. Equality forces a single prime (no cross terms) with e = 1. ∎

Φ is injective only trivially, because M₁ = ln n already determines n. Its purpose is to package the gcd defect with the two logarithmic moments as a coordinate for visual exploration. No theorem about the image of Φ is claimed.

## 6. The viewer

An open-source viewer, K(n) Explorer (“Arithmetic Volume Engine”), plots Φ(n) for 99,999 integers starting at n = 2. Repository and DOI: TBD. The axes can be reassigned among the coordinates. For a selected point the viewer reads out n, its prime-power factorization (labelled “fibre F(n)”), K(n) as an exact fraction, M₁, M₂, Ω, ω and the standard functions τ, φ, σ and rad(n).

&#91;Figure 1: insert the screenshot of K(n) Explorer here.\]

**Figure 1.** K(n) Explorer, showing Φ(n) with x = M₁ = ln n, y = K(n), z = M₂ and colour = Ω(n), for 99,999 integers starting at n = 2. Over this range the viewer reports M₁ ∈ \[0.693, 11.51\], K ∈ \[0, 1.682\] and M₂ ∈ \[0.4805, 132.5\]. The selected point is n = 53838 = 2·3³·997, with K = 1891611746/2898422569 ≈ 0.6526, M₁ ≈ 10.894, M₂ ≈ 51.777, Ω = 5 and ω = 3.

**Observation (empirical).** In this view the points do not fill space uniformly. They form elongated, nearly straight streaks. This is an observation from the picture only. The note proves statements about K along sequences n = mq (Proposition 4.3) and does not analyse the geometry of the full 3D point cloud.

## 7. Worked examples

**n = 12.** G₁₂ = (12, 1, 2, 3, 4, 1, 6, 1, 4, 3, 2, 1), so S(12) = 121 + 1 + 4 + 9 + 25 + 9 + 4 + 1 = 174 and K(12) = 174/121 − 1 = 53/121 ≈ 0.4380. The divisor form gives 121 + 2 + 8 + 18 + 25 = 174. The Pillai form gives P₁(12) = P₁(4)·P₁(3) = 8·5 = 40 and P₂(12) = P₂(4)·P₂(3) = 22·11 = 242, so S = 242 − 80 + 12 = 174. Other small values: K(4) = 1/9, K(6) = 6/25, K(9) = 1/8, K(15) = 12/49.

**n = 53838 = 2·3³·997 (the point selected in Figure 1).** By Proposition 2.4:

- P₁ = 3 · 81 · 1993 = 484,299
- P₂ = 5 · 963 · 995,005 = 4,790,949,075
- S = 4,790,949,075 − 2·484,299 + 53,838 = 4,790,034,315
- (n−1)² = 53837² = 2,898,422,569

Hence K = (S − (n−1)²)/(n−1)² = 1,891,611,746/2,898,422,569 ≈ 0.65263. This agrees with the exact fraction displayed by the viewer, and it lies below the bound of Proposition 4.1, which gives 0.6529.

## 8. Remark: the profile determines the factorization (brute force)

The set of values of G\_n is exactly the set of divisors of n: every gcd(n,k) divides n; conversely a divisor d < n occurs at k = d, and n occurs at k = 0. The prime divisors are the minimal elements greater than 1 under divisibility, because a composite divisor d has a divisor e with 1 < e < d, and e | n. The exponent of p is the largest m with p^m in the set.

This is bookkeeping once the divisor set is known, since n itself is the entry at k = 0. All the work is in producing the set, which costs n gcd evaluations. The smallest k ≥ 2 with gcd(n,k) > 1 is already the smallest prime factor of n, so the procedure is trial division with extra steps. Its cost is exponential in the bit length of n. It is recorded only because it uses the same data as K, and it is not a factoring method.

## 9. Scope and status of claims

- The gcd-sum identities (Propositions 2.3 and 2.4) are classical \[1–4\]. No novelty is claimed for them.
- What this note offers is the definition and normalization of K(n), its trace interpretation, the comb and energy form (Propositions 3.1 and 3.2), the exact formulas of §4, the coordinate Φ, and the viewer.
- A systematic literature search for this exact normalization has not been carried out, and a prior appearance is possible.
- The note makes no claim about primality testing, factoring, or the global geometry of the point cloud in §6.

## References

1. S. S. Pillai, On an arithmetic function, *Journal of the Annamalai University*, II (1933), 242–248.
2. Kevin A. Broughan, The gcd-sum function, *Journal of Integer Sequences* 4 (2001), Article 01.2.2.
3. László Tóth, A survey of gcd-sum functions, *Journal of Integer Sequences* 13 (2010), Article 10.8.1.
4. E. Cesàro, Étude moyenne du plus grand commun diviseur de deux nombres, *Annali di Matematica Pura ed Applicata* (2) 13 (1885), 233–268.
