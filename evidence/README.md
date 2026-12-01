# Data accompanying the enumeration

This page describes the first enumeration. The [independent experiment](independent/README.md) has its own published input, basis, leaf records and resource measurements.

The [answer table](full-s818/exact-results.json) stores large integers as decimal strings. `g4` counts values of birthday at most four. `a_G3` includes the empty antichain. In the production vertex order 0 through 1473, `join_masses[q]` counts nonempty antichains with join `q`, and `D[q]` counts antichains below `q`. The filter count at `q` is `D[negation[q]]`. Each of the 231 entries of `target_counts` gives the root index, trimmed count and full join mass.

| Input or record | Use |
|---|---|
| [Canonical options](data/storage/inputs/games-day3.json), [order matrix](data/storage/inputs/g3_order.bin) | Rebuild the game order from the legal options; compare it under the supplied isomorphism to the labelled order used by the counters. The binary header contains the eight-byte magic, two little-endian 32-bit dimensions and then one little-endian principal-downset bit row per vertex. |
| [44-bit coordinates](data/storage/inputs/g3_rank_coordinates.csv), [coordinate permutation](data/storage/coordinate-permutation.json), [structure](data/interface/structure.json) | Coordinate inclusion represents comparison. The structure file contains the involutions and the partition used for the word-size bound. |
| [Section values](data/interface/section_bounds.json), [class identifiers](data/info/section_status.json) | The 994 exact principal-ideal inputs, comparison intervals and the class labels used in the basis. |
| [Target and basis definitions](restart-exact-target-20261130.json), [trace input tables](restart-20261130/legacy-fiber-inputs.zip), [order witnesses](full-s818/order-witnesses.json.gz) | The 82 equations and 231 representatives. The four ZIP members give the old coordinate order, residual vertex sets, class map and numerical counts. For each of the 66 equality witnesses the image list follows increasing source vertex index; the Boolean flag specifies order reversal. |
| [Known root counts](restart-20261130/crosschecked-kernels.json), [first leaf arrays](restart-20261130/leaves/) | 54 whole-kernel references and 115 initially completed arrays. The 62 partial arrays have 1,517 known entries. A null records a missing entry at this earlier stage. |
| [Raw pages](full-s818/checkpoints/), [completed arrays](full-s818/leaves/) | The two shards contain 392,361 rows of the form `[q, leaf_id, decimal_count]`. Together with the earlier arrays they recover the 62 completed arrays. Each new index is used once. |
| [Compact antichain formula](restart-20261130/antichain-total-formula.json), [bounds](restart-20261130/bounds-certificate.json) | Independent arithmetic paths for checking the final evaluation and comparison with the precursor interval. |
| [Direct counts](full-s818/anchor-recount.json), [trace constants](full-s818/trace-recount.json), [two blocks](full-s818/block-recount.json) | Overflow-checked C++ recounts; each row gives the entry ID, induced size and count. |
| [Original numerical sample](full-s818/independent-leaf-sample.json), [final catalogue audit](full-s818/catalogue-audit.json) | The first selection covered 62 roots. The second covers all 177 decomposed roots. Its rows give catalogue size, multiplicity sum and each attempted independent count as `[leaf_id, vertices, answer]`. One selection overlaps. |
| [Implementation comparison](full-s818/implementation-comparison.json) | Identical compiler flags and algorithm settings on a 737-vertex input, with counts, work metrics and three alternating timings per build. |

## Leaf counts and coverage

Each leaf array belongs to a single root and uses the production planner's leaf order. The first 115 complete arrays account for 53,117 positions. The remaining 62 arrays account for 393,878 positions, of which 1,517 had already been evaluated. Two groups of 32 workers supplied the other 392,361 values, splitting each root by the parity of the leaf index. The replay checks that each missing index occurs once and compares each merged array with its archived copy. For example, root 528 has 17,014 leaves with weighted sum 22,562,981,016,207,174,491,862,769,125,150. Removing its one universally comparable vertex gives a trimmed count one smaller.

The outer partition used a cutoff of 270 vertices. For each remaining connected problem that also had connected incomparability graph, the production counter constructed the Hasse graph of the induced order. At each elimination step it chose a vertex introducing the fewest fill edges among up to 12 lowest-degree candidates. It estimated the number of feasible assignments of each bag before evaluating the tables. A bag exceeding 100,000 assignments or a total exceeding 1,400,000 prompted another chain split. A timeout could also trigger a single-vertex split. A refined count entered the array only after both branches had exact answers. The formulas for the component counts, the chain split and the separator tables are in Section 4 of the [paper](../paper/games-by-day-four.pdf).

For each of the 177 decomposed roots the final audit regenerated the outer partition. It checked that each pivot chain was strict and tested membership of every prefix residual directly using the 44-bit coordinates. It checked the lengths, multiplicities and weighted totals of all 446,995 positions. Each position had multiplicity one. Two early archives also contain a digest of the ordered vertex lists. The other arrays use the deterministic planner to recover the vertex set at each index.

## Numerical cross-checks

The second counter sweeps a frontier of the Hasse graph. It shares the input order with the production counter and uses different state transitions. The original sample reproduced 120 values across the last 62 roots. The catalogue audit selected one nonempty leaf per decomposed root, giving priority to sizes nearest 96 vertices and breaking ties by index. The 177 first choices all completed, with sizes between 73 and 129. One position occurred in both samples, giving 296 distinct numerical comparisons. The selection was deterministic. On the five-point tests, both counters agreed with enumeration of all 32 subsets for each of the 357 partial orders admitting the prescribed linear extension.

The direct, overflow-checked recount covered the 994 known masses and 54 whole-kernel inputs, comprising 1,048 entries on 1,010 distinct vertex sets. The 16 trace constants and the two block counts used to bound the integer range were also recounted.

## Checking each reconstructed mass

Identify a point $q$ with its ideal $I_q$ in the poset of 44 join-irreducibles, and let $M_q$ be the set of maximal members of $I_q$. For $S\subseteq M_q$ let $q_S$ be the point whose coordinate is $I_q\setminus S$. Deleting maximal elements leaves an ideal. The verification uses

$$
\nu(q)=\sum_{S\subseteq M_q}(-1)^{|S|}D(q_S)-\mathbf{1}_{q=\bot}.
$$

An antichain below $q$ with join strictly below $q$ misses at least one member of $M_q$ in its join coordinate. Missing every member of $S$ is equivalent to lying below $q_S$. Inclusion–exclusion thus selects the antichains with join $q$, provisionally assigning the empty antichain to the bottom. The last term removes it. The verifier applies this test to all 1,474 entries and compares the global sums with their affine evaluations. The [program guide](../programs/README.md) gives separate commands for replaying the archive and for fresh numerical counts.
