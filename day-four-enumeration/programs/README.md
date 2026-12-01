# Reproducing the computation

Run `python -B programs/independent/outcome_tests.py` to reproduce the bounds on adaptive outcome tests, two exact day-five longitudes, the change of outcome on adding a star, and the count of fixed games nearest to the extremal pair. The [derivations](../evidence/independent/outcome-tests.md) give the fixed-test theorem and the proof of uniqueness.

Run `python -B programs/independent/geometry.py` to verify the day-four order dimension 99, the forty largest Boolean intervals, and the maximum companion longitude 210. The [proofs and reproduction notes](../evidence/independent/dimension-longitude.md) also locate the intervals in the archived census and derive a day-five dimension bound.

For a separate check on the full 2,948-element generator order, install `ortools` (tested with 9.15.6755) and run `python -B ../day-four-geometry/global_check.py`. It obtains a global chain partition by maximum flow, enumerates its incomparable transversals, and solves a Boolean optimization problem for longitude.

Run `python -B programs/independent/middle_level.py` to verify in both archives that the day-four rank sizes are not unimodal. The [proof and certificate](../evidence/independent/middle-level.md) give the central upper bound and the larger off-centre levels.

Run `python -B programs/independent/outcomes.py` to derive the day-four outcome counts, the number of values fixed by negation and a lower bound for day five from the archived join masses. The [derivation](../evidence/independent/derived-counts.md) includes the small-day comparisons and the width certificate.

### Fresh computation from the published day-three games

Use Python 3.12 or 3.13, GNU C++17 and the Python packages `igraph==1.0.0` and `python-flint==0.9.0`. Run these commands from the `day-four-enumeration/` directory with an empty shard directory.

```sh
python -m pip install igraph==1.0.0 python-flint==0.9.0
python -B programs/independent/check.py
python -B programs/independent/run.py work-independent/shard-0 --workers 32
python -B programs/independent/merge.py work-independent work-independent/shard-0
python -B programs/independent/compare.py work-independent/results.json.gz
```

For two machines, run the counting command on each with `--shards 2 --shard 0` or `--shards 2 --shard 1`, respectively, then pass their two output directories in order to the merge command. The [input and file guide](../evidence/independent/README.md) documents the evidence. To replay the published second computation, pass `evidence/independent/run/shard-0` and `evidence/independent/run/shard-1` to the merge command, choosing a separate output directory.

The independent runner counts the small kernels first, constructs the interval equations from the new order, selects a full-rank basis and evaluates the remaining induced subposets. Native C++ code profiles the trace residuals, builds their covers, verifies chain splits and counts leaves. BLISS in igraph canonicalizes the directed cover graphs. FLINT solves the system exactly over the rationals. Python coordinates batches and records results.

An interrupted or transferred shard can retain complete pages from the current run. Given its saved progress and the regenerated leaf catalogue, `checkpoint.py SHARD CATALOGUE CARRY.json.gz` checks all page indices and emits the completed batch positions. Run the same shard in an empty directory with `--carry CARRY.json.gz`; new page numbering starts after the retained prefix. A complete fresh execution uses the commands above.

The final three roots of shard 0 were distributed to three auxiliary hosts. `tail_worker.py` reconstructs the selected root and evaluates the assigned batches. `tail_gate.py` checks the indices and packed leaf masks before returning those values to the running primary collector. The regular two-shard command evaluates precisely the same leaves on its own hosts.

To repeat the trace comparison, run `traces.py fixed fixed.gz` and `traces.py multi multi.gz` from `programs/independent`, then `benchmark.py fixed.gz multi.gz study.json` with the same interpreter. Pass `--catalogue ../../evidence/independent/run/shard-0/catalogue.json` to check the coverage of the largest roots by the targeted search. Run `rational_study.py fixed fixed-rank.json` and `rational_study.py multi multi-rank.json` to test every candidate against the exact rational span. The Runpod scripts use the authenticated Runpod MCP connection of the local Codex CLI. The repository owner's Windows collector retrieves the two shards, releases the instances and performs the manuscript update and GitHub publication after verification.

### First enumeration

The command-line entry point is [reproduce.py](reproduce.py). The archived replay requires Python 3.10+ and its standard library. Fresh numerical runs also require GNU C++17 with libstdc++, `unsigned __int128` and GNU bitset operations (GCC 14.2 was tested). The resumable launcher uses Bash and SQLite through Python.

Run these from the `day-four-enumeration/` directory.

| Command following `python -B programs/reproduce.py` | What it does |
|---|---|
| `verify` | Rebuild the order from the options, verify 66 bijections, reconstruct the basis, check the 82-by-82 determinant, merge all pages, evaluate the original and compressed formulas and check all 1,474 masses by inclusion–exclusion. Read-only. |
| `small` | Compile both counters. On every naturally labelled five-point poset, compare their results with exhaustive subset enumeration. |
| `audit --workers 2 --report catalogue.json` | Regenerate the 177 outer catalogues. Check the chain, every prefix residual and each archive's weighted sum. Recount selected nonempty leaves with the frontier implementation. The report records unsuccessful attempts as null. |
| `recount --q 111` | Rebuild one join kernel and count it directly using checked arithmetic. |
| `recount --anchors`, `recount --trace-constants`, `recount --blocks` | Recount 1,048 early inputs, 16 trace constants, or the two factors of the arithmetic bound. Add `--report FILE` to save numerical results. |
| `recount --all-masses` | Direct serial route through all 1,474 vertices without using the 82 equations. Large kernels can take substantial time. |
| `leaf evidence/full-s818/leaves/q849.json.gz --samples 2` | Regenerate one root and run a stratified independent leaf check. |

### Repeating the parallel production run

Make a writable copy. The archived pages remain available for comparison. The default run imports the 169 early root totals and known entries of the partial arrays, and schedules the remaining leaf values.

```sh
python -B programs/reproduce.py prepare work-exact
cd work-exact
bash run.sh check
WORKERS=4 bash run.sh run
WORKERS=4 bash run.sh refine
bash run.sh status
```

Rerun `run` and `refine` to resume after interruption. A fully completed database reports 231 exact roots and both global integers. For the original two-machine layout, use the following in each prepared working copy with its respective shard index, 0 or 1. Use a worker count suited to the host.

```sh
bash run.sh build
python -B -m compute.restart_exact.distributed_campaign 0 2 --solver work/ideal_bag_dp --work shard-0 --workers 32
```

Each shard writes numbered pages in its `parts/` directory. For a fresh end-to-end merge, use a separate prepared working copy. Replace the two `evidence/full-s818/checkpoints/{0,1}/` directories in that copy with the new pages from the corresponding shards. Run `python -B -m compute.restart_exact.collect_shards merge`, then `python -B -m compute.restart_exact.verify_publication`. Page boundaries may differ with scheduling; each resulting root array and both global integers must agree.

### Implementation

- [ideal_bag_dp.cpp](compute/restart_exact/ideal_bag_dp.cpp) is the production counter. The default binary uses the original hot path. `G4_CHECK_COUNTS` enables checked scalar arithmetic; `G4_AUDIT_CHAINS` independently recomputes the residual membership of every emitted chain prefix during the catalogue audit.
- [canonical_frontier.cpp](compute/restart_exact/canonical_frontier.cpp) implements the second numerical algorithm. Its single-vertex sweep uses different states from the production tree decomposition.
- [order_witnesses.py](compute/restart_exact/order_witnesses.py) reconstructs the order and tests the actual bijections. [restart_model.py](compute/bounds/restart_model.py) expands the basis equations; [full_totals.py](compute/restart_exact/full_totals.py) solves them and evaluates both totals.
- [solve_campaign.py](compute/restart_exact/solve_campaign.py), [refine_timeouts.py](compute/restart_exact/refine_timeouts.py) and [distributed_campaign.py](compute/restart_exact/distributed_campaign.py) implement local scheduling, recursive refinement and optional sharding. [verify_publication.py](compute/restart_exact/verify_publication.py) is the read-only replay.
