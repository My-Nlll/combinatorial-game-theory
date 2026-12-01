"""Regenerate every outer catalogue and independently recount selected nonempty leaves."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace

from compute.common import iter_bits, read_json
from compute.restart_exact.collect_shards import OUT, SEEDS
from compute.restart_exact.export_ideal_bag_input import full_kernel, load_geometry
from compute.restart_exact.solve_campaign import input_text
from compute.restart_exact.verify_leaf_totals import build, exact_sample, read_plan


def run(workers, report):
    down, up, coords, generators = load_geometry()
    index = {x: i for i, x in enumerate(coords)}
    published = read_json(OUT / "exact-results.json")
    targets = {r["q"]: r for r in published["target_counts"]}
    archives = {int(p.name[1:-8]): p for p in SEEDS.glob("q*.json.gz")}
    archives.update({int(p.name[1:-8]): p for p in (OUT / "leaves").glob("q*.json.gz")})
    if len(archives) != 177:
        raise ValueError("expected 177 decomposed roots")
    with tempfile.TemporaryDirectory(prefix="day-four-audit-") as scratch:
        folder = Path(scratch)
        planner = build("ideal_bag_dp", None, folder, ["-DG4_AUDIT_CHAINS"])
        counter = build("canonical_frontier", None, folder)

        def check(q):
            archive = json.loads(gzip.decompress(archives[q].read_bytes()))
            kernel = full_kernel(q, down, generators)
            n = kernel.bit_count()
            forced = sum(not (kernel & ~(up[v] | down[v])) for v in iter_bits(kernel))
            if archive["q"] != q or archive["n_h"] != n or archive["removed"] != forced:
                raise ValueError(f"root specification disagrees at {q}")
            path = folder / f"root-{q}.txt"
            path.write_text(input_text(q, kernel, coords, forced), encoding="ascii")
            masks, answers, weights, _ = read_plan(planner, path, q, n, kernel, index, coords, archive)
            total = sum(x * w for x, w in zip(answers, weights))
            if total != int(targets[q]["n"]) or total - forced != int(targets[q]["a_trimmed"]):
                raise ArithmeticError(f"weighted count differs at {q}")
            candidates = [i for i, m in enumerate(masks) if m]
            # Fix priorities without reference to any numerical answer. Try a
            # moderately sized leaf and then more tractable near-neighbours.
            candidates.sort(key=lambda i: (abs(masks[i].bit_count() - 96), i))
            attempts = []
            for i in candidates[:3]:
                mask = masks[i]
                options = SimpleNamespace(seconds=2.5, states=120000, max_calls=63)
                value, _, _ = exact_sample(mask, counter, options, coords, down, up)
                attempts.append([i, mask.bit_count(), None if value is None else str(value)])
                if value is not None:
                    if value != answers[i]:
                        raise ArithmeticError(f"independent count differs at {q}/{i}")
                    break
            return {"q": q, "leaves": len(masks), "occurrences": sum(weights),
                    "digest_in_archive": "plan_digest" in archive, "checks": attempts}

        with ThreadPoolExecutor(max_workers=workers) as pool:
            rows = []
            for row in pool.map(check, sorted(archives)):
                rows.append(row)
                print(f"root {row['q']}: {len(rows)}/177", flush=True)
    result = {"selection": "nonempty leaves nearest 96 vertices, increasing ID on ties, first three candidates",
              "states": 120000, "seconds_per_candidate": 2.5, "rows": rows}
    print("Checked", sum(r["leaves"] for r in rows), "outer positions;",
          sum(any(x[2] is not None for x in r["checks"]) for r in rows), "roots numerically sampled.")
    if report:
        report.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    run(args.workers, args.report)
