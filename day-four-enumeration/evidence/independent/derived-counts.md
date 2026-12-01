# Outcomes, negation and a lower bound for day five

The later rank-band argument improves the day-five bound below to \(\log_{10}|G_5|>9.25328\times10^{36}\) and gives a Boolean interval on day five. [Day-five consequence](dimension-longitude.md#a-sparse-central-band-and-a-day-five-consequence)

Write \(G_n\) for the poset of normal-play game values of birthday at most \(n\), and \(g_n=|G_n|\). All numerical results below follow from the [archived day-three join masses](run/results.json.gz). To reproduce them, run `python -B programs/independent/outcomes.py` from the `day-four-enumeration/` directory. The program also tests the outcome and negation formulas against direct Conway comparisons on days one through three.

## Comparison with the preceding day

Set \(P=G_n\). For \(X\in G_{n+1}\), put \(I_X=\{p\in P:p\le X\}\), \(F_X=\{p\in P:X\le p\}\), \(B=\max I_X\), and \(T=\min F_X\). The pair \((B,T)\) consists of antichains satisfying \(b\le t\) for every \(b\in B,t\in T\).

These pairs determine \(X\). Suppose \(X\) and \(Y\) have identical profiles. If \(Y\le X^L\) for a left option of \(X\), then \(X^L\in F_Y=F_X\), contradicting \(X\nleq X^L\). If \(Y^R\le X\) for a right option of \(Y\), then \(Y^R\in I_X=I_Y\), contradicting \(Y^R\nleq Y\). All options in this argument belong to \(P\) when canonical forms are used. Conway comparison gives \(X\le Y\), and the reversed argument gives \(Y\le X\). Thus the map is injective. The Wolfe–Fraser correspondence counts the strictly separated pairs by \(g_{n+1}-g_n\). Weak separation adds precisely the \(g_n\) common singleton pairs, so the injection is a bijection. Negating \(X\) sends its pair to \((-T,-B)\). [Wolfe, *On day n*, §§3, 5](https://library.slmath.org/books/Book56/files/13wolfe.pdf)

## Two exact refinements of the cumulative count

Let \(\nu(q)\) count nonempty antichains of \(P\) with join \(q\), and let \(D(q)\) count all antichains of the principal ideal of \(q\), including the empty one. For a nonempty \(B\) of join \(q\), its compatible \(T\)'s are the antichains of the principal filter of \(q\), numbering \(D(-q)\) by negation.

For \(n\ge1\), the zero game is join-irreducible in \(G_n\) by the Fraser–Hirshberg–Wolfe description. It is therefore join-prime in this finite distributive lattice. Thus \(0\le X\) holds exactly when \(B\) is nonempty and \(0\le\bigvee B\): membership of zero in \(I_X\) is equivalent to the existence of \(b\in B\) above zero. The same argument works for any join-irreducible \(j\in P\), giving

\[
|\{X\in G_{n+1}:j\le X\}|=\sum_{q\ge j}\nu(q)D(-q).
\]

For \(j=0\), denote this count by \(N\). There are \(N-1\) strictly positive values, \(N-1\) strictly negative values, one zero, and \(g_{n+1}-2N+1\) values incomparable with zero.

A profile is fixed by negation exactly when \(T=-B\). An empty \(B\) gives one fixed profile. For nonempty \(B\), the condition \(b\le-b'\) for all \(b,b'\in B\) is equivalent to \(q\le-q\) for \(q=\bigvee B\), since \(\bigwedge(-B)=-q\). Consequently

\[
|\{X\in G_{n+1}:X=-X\}|=1+\sum_{q\le-q}\nu(q).
\]

| Birthday at most | Strictly positive | Strictly negative | Zero | Incomparable with zero | Fixed by negation |
|---|---:|---:|---:|---:|---:|
| 1 | 1 | 1 | 1 | 1 | 2 |
| 2 | 6 | 6 | 1 | 9 | 4 |
| 3 | 217 | 217 | 1 | 1039 | 30 |
| 4 | 194212897439848498353826721934696903266 | 194212897439848498353826721934696903266 | 1 | 59697424420166800796902838338284169454799 | 288629457012137136 |

The last column overlaps the outcome columns. Every nonzero value fixed by negation is incomparable with zero.

## A lower bound for the width of day four

Put \(P=G_3\) and \(s(X)=|I_X|-|F_X|\). If \(X<Y\), then \(I_X\subseteq I_Y\) and \(F_X\supseteq F_Y\), with at least one strict inclusion by injectivity of the profiles. Every level of \(s\) is therefore an antichain of \(G_4\).

For nonempty \(B\) with join \(q\), let \(u(q)=|\downarrow q|\) and

\[
\ell(q)=\max\left(1,\left|\bigcup_{j\le q,\ j\ {\rm join\text{-}irreducible}}\downarrow j\right|\right).
\]

Then \(\ell(q)\le|I_X|\le u(q)\). Indeed, each join-irreducible \(j\le q\) lies below some \(b\in B\) by join-primality. Negation gives the same bounds for \(|F_X|\) with \(t=\bigvee(-T)\). For two nonempty sides the pair of joins \((q,t)\) occurs precisely when \(q\le-t\), with multiplicity \(\nu(q)\nu(t)\). Every game with those joins satisfies

\[
|s(X)|\le\max\{u(q)-\ell(t),u(t)-\ell(q)\}.
\]

With one empty side use radius \(u(q)\) for the nonempty side; with two empty sides use radius zero. Summing multiplicities whose certified radius is at most \(1016\) places at least \(58877494666008165977565251625474452191760\) games in 2,033 levels. Hence the width of \(G_4\) is at least

\[
W=28960892605021232650056690420794123066.
\]

Every subset of an antichain of this size gives a weak pair on \(G_4\) with the other side empty. Either side can be chosen, with only the doubly empty pair counted twice. Therefore \(g_5\ge 2^{W+1}-1\), in particular \(\log_{10}g_5>8.7180\times10^{36}\). For comparison, applying the same pigeonhole argument to all \(2g_3+1=2949\) levels gives only \(\lceil g_4/2949\rceil\) for the width. The certified width bound here is 1.4214 times that baseline.
