# The day-four game lattice is not rank-unimodal

Write \(G_n\) for the poset of normal-play game values of birthday at most \(n\). Let \(c_k\) count the elements of rank \(k\) in \(G_4\), with rank zero at the bottom. Fraser, Hirshberg and Wolfe asked whether the middle level of each game lattice is the largest. Wolfe also asked whether the ranks increase weakly up to the middle. For \(n\leq3\) the middle level is largest. [Fraser, Hirshberg and Wolfe, §4](https://emis.dsd.sztaki.hu/journals/INTEGERS/papers/a6int2003/a6int2003.pdf#page=10) · [Wolfe, pp. 127 and 130](https://library.slmath.org/books/Book56/files/13wolfe.pdf)

**Proposition.** The first counterexample is \(G_4\). Its middle rank satisfies
\[
c_{1474}\ \leq\ 2107813953916796534393772938889381744.
\]
Some \(k\in[513,1453]\) and its reflection \(2948-k\) both satisfy
\[
c_k=c_{2948-k}\ \geq\ 22312532310569885119949736245251170816 .
\]

## Rank in terms of preceding-day comparisons

Set \(P=G_3\) and \(m=|P|=1474\). For \(X\in G_4\) put \(I=\{p\in P:p\le X\}\), \(F=\{p\in P:X\le p\}\), and \(J=-F\), an ideal of \(P\). The comparison profile identifies \(G_4\) with the pairs \((I,J)\) of ideals for which \(x\le-y\) for every \(x\in I,y\in J\). For the injection by Conway comparison and the count that proves surjectivity see the [comparison profile proof](derived-counts.md).

Along a strict chain, \(I\) grows by inclusion and \(F\) shrinks, with at least one strict change at each step. Thus \(m+|I|-|J|\) increases strictly. It takes values 0 and \(2m\) at the bottom and top. Every maximal chain contains \(2m+1\) elements by Fraser–Hirshberg–Wolfe, Theorem 6. Consequently the expression increases by exactly one at every cover and equals the true rank. Negation exchanges \(I\) and \(J\), giving \(c_k=c_{2m-k}\).

## A counting certificate for the middle rank

Group ideals \(I\) by their join \(q\) in \(P\), assigning the empty ideal to the lattice bottom. Their counts \(f(q)\) are the archived nonempty antichain join masses, with one added at the bottom. If \(t=\bigvee J\), the compatible classes are precisely the pairs \(q\le-t\). Each class has \(f(q)f(t)\) elements.

More generally, if \(A_q(z)=\sum_{I:\,\vee I=q}z^{|I|}\), the rank generating polynomial on the next day is
\[
\sum_k c_kz^k=z^m\sum_{q\le-t}A_q(z)A_t(z^{-1}).
\]
This follows term by term from the rank formula and also holds with \(P=G_n\) and \(m=g_n\). The certificate below uses the values \(A_q(1)\) and bounds on coefficient support.

For fixed \(q\), every such \(I\) lies inside \(\downarrow q\) and contains
\[
K_q=\bigcup_{\substack{j\le q\\ j\ \text{join-irreducible in }P}}\downarrow j.
\]
Indeed \(j\le\bigvee I\) implies \(j\le x\) for some \(x\in I\) by join-primality in the finite distributive lattice \(P\). Define \(l_q=|K_q|\), \(u_q=|\downarrow q|\). To have \(|I|=|J|\), their common size must lie in \([a,b]=[\max(l_q,l_t),\min(u_q,u_t)]\). An empty interval contributes zero. Otherwise define
\[
H_q(a,b)=\min\left(f(q),\sum_{k=a}^b {u_q-l_q\choose k-l_q}\right).
\]
Choosing the optional points as an arbitrary subset gives the binomial bound. Taking the minimum with \(f(q)\) bounds the number of ideals of type \(q\) in the permitted range. The number of pairs of equal size in the class is therefore at most \(H_q(a,b)H_t(a,b)\).

Of the 654,647 classes, 254,067 have overlapping size ranges. Summing the product bound over those classes gives the displayed upper bound for \(c_{1474}\). Even averaging all \(g_4\) games over the 2,949 ranks gives a largest level of at least \(20374991595471854117874022306596664382\), already greater than the central upper bound.

For a localized witness, the two largest classes each contain \(20996092904246261897872701806781351737400\) games. In one class the ranges for \((|I|,|J|)\) are \([34,163]\) and \([184,995]\), respectively. Thus all its games have ranks from 513 through 1453, inclusive. Dividing the class size by 941 and rounding up proves the claimed lower bound for one of these ranks. The other class is its image under negation.

## Reproduction

Run the following from the `day-four-enumeration/` directory.

~~~sh
python -B programs/independent/middle_level.py
~~~

The [verifier](../../programs/independent/middle_level.py) computes the integer inequalities in both archived labellings. The independent archive uses the coordinates reconstructed from published canonical forms. For the original archive the verifier reads the binary order relation and recovers each join-irreducible by testing whether its strict ideal is principal. It also checks the sum of the class sizes against the exact \(g_4\). The certificate bounds the middle level and locates a larger level in a stated interval. Its evaluation requires neither the full day-four rank polynomial nor a new cloud computation.
