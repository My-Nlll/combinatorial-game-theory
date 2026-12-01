# Reproducing the computation

The command-line entry point is [reproduce.py](reproduce.py). The archived replay requires Python 3.10+ and its standard library. Fresh numerical runs also require GNU C++17 with libstdc++, `unsigned __int128` and GNU bitset operations (GCC 14.2 was tested). The resumable launcher uses Bash and SQLite through Python.

Run these from the repository root.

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
