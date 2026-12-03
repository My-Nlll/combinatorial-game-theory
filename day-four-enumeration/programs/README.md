# Reproducing the enumeration

Run the commands from the `day-four-enumeration/` directory with Python 3.12 or 3.13. Install the packages used for graph isomorphism and exact linear algebra.

```sh
python -m pip install igraph==1.0.0 python-flint==0.9.0
python -B programs/reproduce.py verify
```

`verify` reads both published shards, checks ownership and coverage of the leaf occurrences, solves the trace equations, and compares the resulting 1,474 join counts, principal-ideal counts and two totals with the [published table](../evidence/independent/run/results.json.gz).

With GNU C++17 on the path, `python -B programs/reproduce.py audit` also regenerates the leaf catalogues and checks selected leaves with a separate frontier algorithm. `python -B programs/reproduce.py small` compares both C++ counters with exhaustive subset enumeration on all 357 naturally labelled five-point posets.

## Computing from the game forms

```sh
python -B programs/independent/check.py
python -B programs/independent/run.py work-independent/shard-0 --workers 32
python -B programs/independent/merge.py work-independent work-independent/shard-0
python -B programs/independent/compare.py work-independent/results.json.gz
```

Start with an empty output directory. The new run builds its order from the [published canonical forms](../evidence/independent/input/games.txt), counts small kernels, selects its trace equations, and counts the remaining leaves. Only the final comparison reads the published result table. For two machines, add `--shards 2 --shard 0` or `--shards 2 --shard 1` to the counting command on each and pass both shard directories to the merge command in that order.

## Consequences of the count

`python -B programs/independent/geometry.py` reproduces the rank-band bound used in the paper. `middle_level.py` in the same directory gives a shorter test of non-unimodality. `outcomes.py` and `outcome_tests.py` derive outcome counts and related day-five bounds. The [geometry project](../../day-four-geometry/README.md) gives a separate certificate for dimension and longitude.

The [first enumeration and its original commands](https://github.com/My-Nlll/combinatorial-game-theory/tree/b6e52e86a639be636f8420ee9f32e3ffb10fc0fd/day-four-enumeration/programs) are available in the version that published them.
