# Outcome tests and the games of maximum longitude

Let \(o(X+T)\) be the normal-play outcome of a disjunctive sum, with both choices of starting player taken into account. An outcome test chooses \(T\) and observes this four-valued result. Write \(G_n\) for the values born by day \(n\), \(g_n=|G_n|\).

## Fixed and adaptive tests

Exactly \(g_n\) tests fixed in advance are necessary and sufficient to distinguish all of \(G_{n+1}\), even allowing tests of arbitrary finite birthday. The probes \(T=-p\), \(p\in G_n\), recover \(I_X=\{p:p\le X\}\) and \(F_X=\{p:X\le p\}\) from the two outcome bits. Those sets determine \(X\). On a chain of \(2g_n+1\) values in \(G_{n+1}\), the two bits of any probe are respectively increasing and decreasing, each changing at most once. Its outcome distinguishes at most two adjacent pairs. This gives 1,474 fixed probes on day four and exactly \(60\,085\,850\,215\,046\,497\,793\,610\,491\,782\,153\,563\,261\,332\) on day five. [Comparison profiles](derived-counts.md) · [Fraser, Hirshberg and Wolfe, Theorem 6](https://emis.dsd.sztaki.hu/journals/INTEGERS/papers/a6int2003/a6int2003.pdf#page=10)

On day four an adaptive strategy takes at most 432 tests. First use the 65 distinct old join-irreducibles and their negatives to obtain \(q=\bigvee I_X,\ t=\bigvee(-F_X)\). The remaining unknown ideal memberships occur inside the two residual posets \(H_q,H_t\) after deleting the 65 queried points. For a chain containing \(l\) remaining points, binary search for its unknown prefix costs at most \(\lceil\log_2(l+1)\rceil\). Summing this over the constructed chain partitions of the two residuals and taking the worst admissible pair gives 367. A depth-\(k\) decision tree has at most \((3^{k+1}-1)/2\) distinguishable values, since the second-player-win outcome fixes \(X=-T\). This implies a lower bound of 86. For general \(n\), applying Linial and Saks's splitting theorem to the residual ideal lattice gives query complexity \(\Theta(\log g_{n+1})\), with unrestricted preprocessing. [Linial and Saks, *Every poset has a central element*](https://doi.org/10.1016/0097-3165(85)90087-1)

## Uniqueness and operational meaning of longitude

Write \(\tau X=X^\bullet\). Recall the bound \(\operatorname{long}_4(X)\le v(s)+v(-s)\) for any profile separator \(s\). Exactly ten separators attain the value 210 in this upper bound. Each of their scopes has a unique maximum antichain of two-point orbits in the ordering used to compute \(v\). A maximizing ideal must choose one endpoint of every orbit in that antichain. Including its downward closure and excluding its mate's upward closure gives all possible orientations, by branching on any orbit still undecided. Only two separators permit maximizers on both sides. All remaining memberships there are forced. The two profiles give \(h=\{0,\{1\mid0\}\mid0,\{0\mid-1\}\}\) and \(\tau h\). Both have birthday three and rank 1474 on day four. A separate optimization on all 2,948 generators excludes each old \(p\in\{h,\tau h\}\) by imposing \(p\in I_X\Rightarrow p\notin F_X\). The resulting proven optimum is 209. [Orbit bound and certificates](dimension-longitude.md)

For \(n\ge1\) and \(X\in G_{n+1}\) distinct from \(\tau X\), the number of \(T\in G_n\) distinguishing the pair is
\[
 2\operatorname{long}_{n+1}(X)-2{\bf1}_{X\in G_n}.
\]
The number of individual comparison bits changed is the Hasse distance \(2\operatorname{long}_{n+1}(X)\). Since \(X,\tau X\) are incomparable, a test changing both bits has an equality on one side and incomparability on the other, hence \(-T=X\) or \(-T=\tau X\). Thus \(h,\tau h\) have different outcomes on 418 of the 1,474 old tests, a maximum over all day-four companion pairs. A cover neighbour of \(h\) also attains 418. It has longitude 209 since longitude changes by at most one on a cover edge and the two global maximizers are 420 edges apart. It has birthday exactly four since comparable distinct old games differ in both profile coordinates.

## Fixed games closest to the extremal pair

There are exactly **3,455,837,353,120** companion-fixed games at Hasse distance 210 from \(h\). They are simultaneously the fixed games closest to \(\tau h\). To see the counting principle, let \(E\) denote the ideal representing a game in \(J(Q)\), and put \(A=E\setminus\tau E\). In the interval \([E\cap\tau E,E\cup\tau E]\) the free generators are \(A\) and \(\tau A\). No point of one set is comparable with a point of the other, since such a comparison would violate one of the two ideals. Thus the interval is \(J(A)\times J(A)\) in coordinates identified by \(\tau\); the companion exchanges the factors. Its fixed ideals lie on the diagonal and each has distance \(|A|\) from \(E\). An ideal outside this interval also differs on a coordinate where \(E,\tau E\) agree, so a fixed ideal there has greater distance.

For \(E=h\), put \(S=\downarrow h\setminus\downarrow \tau h,\ T=\uparrow\tau h\setminus\uparrow h\) in \(G_3\). Both have 105 elements; they are the upper- and lower-copy indices of \(A\). To count its antichains, choose \(B\) in \(S\) and choose a compatible antichain in \(T\) above every element of \(B\). Every nonempty \(B\) has join in \(S\), since a member not below \(\tau h\) remains so on taking joins. With \(\mu_S(q)\) the nonempty join masses calculated by subtraction from \(a(S\cap\downarrow q)\), the count is
\[
 a(T)+\sum_{q\in S}\mu_S(q)a(T\cap\uparrow q)=3\,455\,837\,353\,120 .
\]
The ideal-counting routine works on scopes of size at most 105. As a consequence the whole interval between meet and join contains exactly \(11\,942\,811\,811\,219\,447\,573\,734\,400\) values.

## Adding one star

For \(X\in G_4\), the outcome of \(X+*\) records the comparison of \(X\) to \(*\). The two old values \(0,*\) are join-irreducible and self-negative, so both pairs of outcome bits are constant in every class \(C(q,r)\). Summing its known size gives the following joint distribution. Here \(L,R,N,P\) mean that Left, Right, the next player or the previous player, respectively, has a winning strategy.

| \(o(X)\) vs. \(o(X+*)\) | \(L\) | \(R\) | \(N\) | \(P\) |
|---|---:|---:|---:|---:|
| \(L\) | \(a\) | 0 | \(b\) | 0 |
| \(R\) | 0 | \(a\) | \(b\) | 0 |
| \(N\) | \(b\) | \(b\) | \(c\) | 1 |
| \(P\) | 0 | 0 | 1 | 0 |

Here \(a=16394781816935540019683884678092495700\), \(b=177818115622912958334142837256604407566\), \(c=59341788188920974880234552663770960639666\). Exactly \(4b+2\) outcomes change, about **1.18376034%**. The testing formula for \(0,*\) then gives \(\operatorname{long}_5(0)=2b+2=355636231245825916668285674513208815134\).

For the singleton class with \(I=\downarrow0,\ -F=\downarrow\{*\mid0\}\), the principal ideal and filter differences give the larger exact day-five longitude \(501623546968724379417566968741450870948\). The verifier checks this value both by cumulative sums using lattice meets and by direct tests on every class.

More generally let \(X\in G_4\) have principal profile \(I_X=\downarrow q,\ -F_X=\downarrow t\) for join-irreducibles \(q,t\in G_3\) with \(q\le-t\). Write \(f(v)\) for the number of day-three ideals with join \(v\), including the empty ideal at the bottom, and \(D(w)=a(\downarrow w)\). Define
\[
 Z(q,t)=\sum_{v\ge t} f(v)D(q\wedge(-v)).
\]
A profile with joins \(u,v\) lies below \(X\) precisely when \(u\le q\) and \(t\le v\); the latter condition forces membership of \(t\) by join-primality. Summing over the compatible joins \(u\le q\wedge(-v)\) gives \(Z(q,t)\). To be below both \(X\) and its companion, the corresponding conditions are \(u\le q\wedge\tau q\) and \(v\ge t\vee\tau t\). Hence the contribution to longitude from the principal ideal of \(X\) is \(Z(q,t)-Z(q\wedge\tau q,t\vee\tau t)\). Negation interchanges \(q,t\) and gives the contribution from the principal filter. Adding both terms at \(q=0,\ t=\{*\mid0\}\) gives the displayed value.

## Reproduction

Run the commands from the `day-four-enumeration/` directory. The first program checks orientation feasibility in both archived labellings. The second uses OR-Tools to optimize after excluding the two old values. The third verifies the outcome table, test bounds and closest-fixed count.

~~~sh
python -B programs/independent/geometry.py
python -B ../day-four-geometry/global_check.py
python -B programs/independent/outcome_tests.py
~~~
