# The number of games born by day four

**Masiyuan Niu** · Computer-assisted enumeration of normal-play short partizan game values.

Let $G_n$ be the set of values of canonical birthday at most $n$. Antichains include the empty antichain.

| Quantity | Exact integer | Scientific notation (rounded) |
|---|---:|---:|
| Number of games born by day four | 60,085,850,215,046,497,793,610,491,782,153,563,261,332 | 6.008585021505 × 10⁴⁰ |
| Number of antichains of the day-three lattice | 2,703,848,758,006,138,621,060,278,905,236,196 | 2.703848758006 × 10³³ |

1. **Paper.** The [English paper](paper/games-by-day-four.pdf) and its [LaTeX source](paper/games-by-day-four.tex) give the definitions, counting identities, algorithms, proof and scope of the numerical checks.
2. **Evidence.** The [data guide](evidence/README.md) describes the finite inputs, the raw leaf records and their relationship to the [exact integers and 1,474 pointwise entries](evidence/full-s818/exact-results.json).
3. **Software.** The [program guide](programs/README.md) gives commands for arithmetic replay, fresh counts, independent tests, and parallel reruns.

The [independent replication](evidence/independent/README.md) starts from the published 1,474 canonical forms and regenerates the equations and counts. Its records are kept separately from the first enumeration.

To check the archived computation, run this from the `day-four-enumeration/` directory with Python 3.10 or later. It uses the standard library and reads the evidence in place.

```sh
python -B programs/reproduce.py verify
```

For fresh numerical checks with GNU C++17, run `python -B programs/reproduce.py small` or `python -B programs/reproduce.py audit`. The catalogue audit regenerates all 446,995 outer leaf positions. The original and final audits together independently counted 296 distinct leaves with a second algorithm. All other leaf values enter the replay as outputs of the production counter.

**中文导读。** 这里的“第四天”包含此前各天已出现的值。论文从相容反链对推导计数公式，按非空反链的并分组，最终给出 1,474 个点的逐点计数。上面的三个入口分别对应论文、计算证据和复现程序。
