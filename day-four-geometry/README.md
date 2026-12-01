# Order dimension and companion longitude on day four

**Masiyuan Niu** · [Paper (PDF)](paper/dimension-and-longitude.pdf) · [LaTeX source](paper/dimension-and-longitude.tex)

The lattice of short partizan games born by day four has order dimension **99** and exactly **40** Boolean intervals of that dimension. Its maximum companion longitude is **210**. The only maximizers are the two games displayed in Theorem 1.1. They are companions of one another and lie on rank 1474. Removing them leaves maximum longitude **209**. The question of day-four dimension and longitude appears in [Nowakowski, problem E7](https://library.slmath.org/books/Book71/files/GONC6-04.pdf#page=31).

## Reproducing the results

From the research repository root, run the following with Python 3.10 or later. The replay requires only the standard library.

```sh
python -B day-four-geometry/verify.py
```

The [certificate](chain-partitions.json.gz) contains two lists of 1,474 chain partitions. The first covers each principal ideal of the day-three order. The second covers the two-element companion orbits meeting each principal ideal, using the orbit order of Section 4. Entries within chains are listed in increasing vertex order. The replay checks coverage and comparability before using any chain count. It enumerates the tight antichains, resolves both possible orientations of their orbits, and prints the rows used in the two tables and the canonical forms of both extremizers.

The sole external game data are the [canonical forms](../day-four-enumeration/evidence/independent/input/games.txt) from the [ancillary material of Clow, Davies and McKay](https://arxiv.org/abs/2505.06206v1). The [input reader](../day-four-enumeration/programs/independent/order.py) checks their comparisons against the ideal coordinates. Neither the certificate replay nor its generator reads any fourth-day census totals or join counts.

To regenerate the certificate with GNU C++17 and libstdc++ installed, run the following from the same directory. The generator recompiles the [matching program](../day-four-enumeration/programs/independent/geometry_width.cpp) in a temporary directory and writes the two partition lists.

```sh
python -B day-four-geometry/build_certificate.py
python -B day-four-geometry/verify.py
```

A [separate check on all 2,948 generators](global_check.py) constructs a global chain partition with maximum flow and maximizes longitude twice using CP-SAT. It also enumerates all maximum antichains of the global order. The tested environment for this check was Python 3.13 with the versions below.

```sh
python -m pip install igraph==1.0.0 ortools==9.15.6755
python -B day-four-geometry/global_check.py
```
