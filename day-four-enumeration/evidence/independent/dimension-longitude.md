# Order dimension, Boolean intervals and companion longitude on day four

Let \(G_n\) be the lattice of normal-play partizan game values born by day \(n\). The order dimension of \(G_4\) is **99** and its maximum companion longitude is **210**. Problem E7 in Richard J. Nowakowski's 2025 collection records Siegel's question about the dimension and maximum longitude of this lattice. E7 specifies the longitude formula and leaves “dimension” unqualified. Here it denotes the order dimension, the minimum number of chain coordinates needed for an order embedding. The proofs below use the order and companion on the 1,474 preceding-day values. The conclusions about frequencies and ranks additionally use the archived exact counts. [Problem E7, pp. 84–85](https://library.slmath.org/books/Book71/files/GONC6-04.pdf#page=31) · [Wolfe, *On day n*, §3](https://library.slmath.org/books/Book56/files/13wolfe.pdf#page=4)

## Order dimension from the preceding day

Write \(P=G_n\), and let \(I=\{p\in P:p\le X\}\), \(F=\{p\in P:X\le p\}\) for \(X\in G_{n+1}\). The possible profiles are exactly the ideal–filter pairs with \(i\le f\) for all \(i\in I,f\in F\). Their order is inclusion of \(I\) and reverse inclusion of \(F\). Indeed these inclusions exclude \(Y\le X^L\) and \(Y^R\le X\) when testing \(X\le Y\), and necessity follows by transitivity. [Proof that the profiles exhaust the lattice](derived-counts.md)

Form a poset \(Q\) from two copies of \(P\), each with its original order. Add the relations \(L_x<U_y\) exactly when \(y\nleq x\). An ideal of \(Q\) represents \(X\) by putting \(U_y\) in the ideal for \(y\in I\), and \(L_x\) in it for \(x\notin F\). The cross relations impose exactly the profile condition. Thus \(G_{n+1}\cong J(Q)\), where \(J\) denotes the lattice of ideals. In particular, \(\operatorname{rk}(X)=|P|+|I|-|F|\).

Let \(w(s)=\operatorname{width}(\downarrow s)\), with width the largest size of an antichain. For every \(n\ge0\),
\[
\boxed{\displaystyle \dim G_{n+1}=\max_{s\in G_n}\bigl(w(s)+w(-s)\bigr).}
\]
An antichain of \(Q\) consists of upper-copy indices \(B\) and lower-copy indices \(T\), antichains in \(P\) satisfying \(b\le t\) for every \(b\in B,t\in T\). A separator \(s\in[\bigvee B,\bigwedge T]\) exists, with empty join and meet taken at bottom and top. Then \(B\subseteq\downarrow s\), \(T\subseteq\uparrow s\). For any \(s\), maximum antichains in these two scopes can be chosen independently, and negation identifies the width of \(\uparrow s\) with \(w(-s)\).

To see that this width of \(Q\) equals the order dimension of \(J(Q)\), partition \(Q\) into \(d=\operatorname{width}(Q)\) chains by Dilworth's theorem. The prefix sizes of an ideal on those chains embed \(J(Q)\) in a product of \(d\) chains. In the other direction, any \(d\)-element antichain \(A\) yields a Boolean interval \([\downarrow A\setminus A,\downarrow A]\) of dimension \(d\). The Boolean lattice on \(d\) points requires \(d\) coordinates because one chain coordinate can witness at most one of the \(d\) failures \(\{i\}\nsubseteq [d]\setminus\{i\}\).

On day four precisely two separators attain 99. They are negatives of each other, with widths \(20+79\) and \(79+20\). They have ranks 15 and 29 in \(G_3\) (IDs 265 and 1211 in the independent archive). The interval from the lower one to the upper one contains 529 games. Every separator for an antichain of size 99 must be a maximizer, and its separators form an interval. Thus each such antichain has a unique separator.

## The forty largest Boolean intervals

For the first maximizing separator there are ten maximum antichains on the side of width 20 and two on the side of width 79. The other separator interchanges these counts. Thus there are \(10\cdot2+2\cdot10=40\) antichains of size 99 in \(Q\). Each gives exactly one Boolean interval of dimension 99. Indeed an interval \([H,K]\) in \(J(Q)\) is isomorphic to \(J(K\setminus H)\). It is Boolean precisely when its free points \(K\setminus H\) are an antichain. If that antichain has maximum size, every remaining point is comparable with one of its members, forcing membership of all points below it and exclusion of all points above it. This counts convex Boolean intervals. Boolean sublattices can also be embedded by maps that skip intermediate ranks.

The two families of twenty attain rank ranges \(866\)–\(992\) and \(1956\)–\(2082\), respectively. The minimum Hasse-graph distance between the two families is **964**. Of the 380 pairs within a family (both families counted), 316 intersect. The dimensions of their nonempty intersections are \(78,79,92,93,94,95,96,97,98\). To verify this, work with ideal endpoints. The distance from \([a,b]\) to \([c,d]\) is \(|a\setminus d|+|c\setminus b|\). Those coordinates are forced to differ. The ideals \(a\cup(c\cap b)\) and \(c\cup(a\cap d)\) attain the bound since Hasse distance between ideals is symmetric-difference size. At distance zero the intersection is \([a\cup c,b\cap d]\).

## Where the largest intervals sit in the census

Classify each game by \(q=\bigvee I\), \(r=\bigwedge F\). The 654,647 admissible classes are indexed by \(q\le r\) in \(G_3\). For \(s\in P\), put \(K_s=\bigcup_{j\le s,\,j\ {\rm join\text{-}irreducible}}\downarrow j\), \(R_s=\downarrow s\setminus K_s\). Since join-irreducibles are join-prime and generate \(P\), the ideals with join \(s\) are precisely the ideals between \(K_s\) and \(\downarrow s\), including the empty ideal at the bottom. Thus a class \((q,r)\) is an interval isomorphic to \(J(R_q)\times J(R_{-r})^{\rm op}\). Its largest Boolean interval has dimension \(\operatorname{width}(R_q)+\operatorname{width}(R_{-r})\), also its order dimension whenever the class contains at least two elements. This follows by applying the chain argument above to the disjoint union of \(R_q\) and \(R_{-r}^{\rm op}\).

Exactly **two** classes have full dimension 99: \((s,s)\) at the two maximizing separators. An independent comparison of all class sizes singles out exactly these two as the largest. Each contains \(20996092904246261897872701806781351737400\) games, together **69.88697947…%** of the census. Four of the forty Boolean intervals lie entirely in their respective largest class. Each of the other 36 meets its class in a 98-dimensional face. These incidence counts follow by intersecting the ideal endpoints as above.

The two locations can therefore be identified from the preceding-day order before evaluating any join masses. For comparison, the width-maximizing diagonal cells on days 1, 2 and 3 also attain peak mass. On day two an off-diagonal cell ties both diagonal winners. Whether the diagonal coincidence persists for all days is open in this analysis.

## Maximum companion longitude

Let \(\tau:X\mapsto X^\bullet\) be Siegel's companion involution. For \(n\ge1\) it preserves \(P=G_n\) and commutes with negation. Put \(J=-F\), and let \(s(I)\) count two-point \(\tau\)-orbits in \(P\) of which \(I\) contains exactly one point. The join of \(X\) and \(\tau X\) has ideal \(I\cup\tau I\) and filter \(F\cap\tau F\). Hence
\[
\operatorname{long}_{n+1}(X)
=\operatorname{rk}(X\vee\tau X)-\operatorname{rk}(X)=s(I)+s(J).
\]
Equivalently this longitude is the minimum Hasse distance to a companion-fixed value. A fixed ideal in \(Q\) must change at least one coordinate of each split orbit. The fixed value \(X\vee\tau X\) attains the bound. The distance from \(X\) to \(\tau X\) itself is twice the longitude.

Order the two-point orbits by \(A<B\) if every member of \(A\) lies below every member of \(B\) in \(P\). Orbits split by an ideal are an antichain, since choosing any member of \(B\) forces all of \(A\). Write \(v(q)\) for the width of this orbit poset restricted to the orbits meeting \(\downarrow q\). For any profile choose \(q\in[\bigvee I,\bigwedge F]\). Then
\[
\operatorname{long}_{n+1}(X)\le v(q)+v(-q).
\]
Computing all 1,474 widths gives \(\max_q(v(q)+v(-q))=210\). For a matching lower bound take the old game
\[
h=\{0,\{1\mid0\}\mid 0,\{0\mid-1\}\}.
\]
Here \(h=-h\), \(I=J=\downarrow h\), and its principal ideal splits 105 orbits. Both \(h\) and its companion attain longitude 210 on the central rank 1474 of \(G_4\). An exhaustive check within \(G_3\) finds exactly those two old witnesses. The maximum is certified over all of \(G_4\). The subsequent [classification of extremizers](outcome-tests.md#uniqueness-and-operational-meaning-of-longitude) excludes all other day-four games and gives 209 as the second-largest longitude.

## A sparse central band and a day-five consequence

Of all games in \(G_4\), **at most 0.174815%** have ranks 1414 through 1534 inclusive. Write \(l_q=|K_q|\), \(u_q=|\downarrow q|\), \(t=-r\), and \(d=\operatorname{width}(R_q)+\operatorname{width}(R_t)\). In a class \((q,r)\), a profile in that band satisfies
\[
(u_q-|I|)+(|J|-l_t)\le u_q-l_t+60.
\]
The first summand counts the filter \(\downarrow q\setminus I\) in \(R_q\), the second the ideal \(J\setminus K_t\) in \(R_t\). A chain partition of each residual identifies a pair of such sets by its suffix or prefix lengths, a vector of \(d\) nonnegative integers. Exchanging \(q,t\) gives a second bound. Put \(k=60+\min(u_q-l_t,u_t-l_q)\). For \(k<0\) the contribution vanishes. Otherwise it is bounded by the smaller of the exact class size and \(\binom{k+d}{d}\), the number of nonnegative vectors of sum at most \(k\).

The summed upper bound is \(105038741132445809112089515920491581170\). With radius zero in place of 60, the same calculation bounds the size of the middle rank by \(868688501523505804315486839081425618\), below the mean \(g_4/2949\). Negation divides the complement of the radius-60 band equally between the two sides. Each side therefore contains more than 49.91259% of the games. The bound gives no exact location or count of the modes.

Conversely, summing the classes whose *entire* rank range lies within 1,016 levels of the centre places at least \(58877494666008165977565251625474452191760\) games in that larger band. Subtracting the central upper bound and dividing by the remaining 1,912 ranks gives
\[
\operatorname{width}(G_4)\ \ge\ W=30738732178282280422831151730938263918.
\]
In the dimension formula take \(s=\top\) of \(G_4\). Then \(w(s)=\operatorname{width}(G_4)\) and \(w(-s)=1\). Consequently \(G_5\) contains a Boolean interval of dimension at least \(W+1\), and \(\log_{10}|G_5|\ge (W+1)\log_{10}2>9.25328\times10^{36}\).

## Reproduction

Run the following from the `day-four-enumeration/` directory with Python, python-igraph and GNU C++17 with libstdc++.

~~~sh
python -B programs/independent/geometry.py
~~~

The [verifier](../../programs/independent/geometry.py) uses the published canonical forms to check the companion recursion by Conway comparison on every old value. It repeats all day-four numerical tests using the original archive's order and labels. Each [native width computation](../../programs/independent/geometry_width.cpp) constructs and checks a covering chain partition and an antichain of the same size. For the two maximizing separators the verifier exhausts incomparable transversals of the chain partitions, reconstructs all cube endpoints, and intersects them with the two dominant classes. Direct ideal enumeration gives dimensions \(2,3,6\) and maximum longitudes \(1,2,6\) on days 1, 2 and 3, respectively.

A [global check](../../../day-four-geometry/global_check.py) uses OR-Tools on the full \(Q\). Maximum flow on its directed cover graph supplies a verified partition into 99 chains. Exhausting the incomparable transversals before identifying their separators reproduces all forty maximum-size antichains and the distance between the two families. A separate CP-SAT model maximizes the number of split orbits over the ideals of \(Q\). It checks the returned ideal and requires a proven optimum of the same value as the witness. Run `python -B ../day-four-geometry/global_check.py` to repeat both calculations.
