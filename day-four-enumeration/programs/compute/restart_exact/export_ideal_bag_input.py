"""Export a root (or a reproducible large-child branch) for ideal_bag_dp.cpp.

Run from the project root with:
python -B -m compute.restart_exact.export_ideal_bag_input 717 branch.txt --at-most 270
"""
from __future__ import annotations

import argparse
import json
from functools import reduce
from operator import and_, or_
from pathlib import Path

from compute.common import INTERFACE, ROOT, iter_bits, read_order
from compute.join_histogram.common import ORDER, load_ideal_masks


def load_geometry():
    down, up = read_order(ORDER)
    coords = load_ideal_masks()
    by_coord = {value: index for index, value in enumerate(coords)}
    generators = [
        by_coord[reduce(and_, (x for x in coords if x & (1 << bit)))]
        for bit in range(44)
    ]
    return down, up, coords, generators


def full_kernel(q, down, generators):
    return down[q] & ~reduce(or_, (down[j] for j in generators if (down[q] >> j) & 1), 0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("q", help="Target index, or 'all' for the weighted global frontier catalogue")
    parser.add_argument("output", type=Path)
    parser.add_argument("--at-most", type=int, help="Descend the larger child until this size")
    args = parser.parse_args()
    if args.at_most is not None and args.at_most < 1:
        parser.error("--at-most must be positive")

    down, up, coords, generators = load_geometry()
    target = json.loads((ROOT / "evidence" / "restart-exact-target-20261130.json").read_text())

    if args.q == "all":
        if args.at_most is not None:
            parser.error("--at-most applies to a single target")
        pilot = set(target["pilot_target_ids"])
        rows = [r for r in target["targets"] if r[0] not in pilot]
        sym = json.loads((INTERFACE / "structure.json").read_text())["symmetry"]
        with args.output.open("w", encoding="ascii", newline="\n") as out:
            print(len(coords), len(rows), file=out)
            for i, x in enumerate(coords):
                print(x, i, sym["negation"][i], sym["companion"][i], sym["companion_negation"][i], file=out)
            for row in rows:
                q = row[0]
                mask = full_kernel(q, down, generators)
                print(row[-1], q, mask.bit_count(), 0, 0, file=out)
                for v in iter_bits(mask):
                    print(coords[v], file=out)
        return

    q = int(args.q)
    row = next((r for r in target["targets"] if r[0] == q), None)
    if row is None:
        parser.error("q must be a target in the exact-restart table")

    selected = full_kernel(q, down, generators)
    offset = len(row[4])
    while args.at_most is not None and selected.bit_count() > args.at_most:
        def key(v: int) -> tuple[int, int, int]:
            low, high = (selected & down[v]).bit_count(), (selected & up[v]).bit_count()
            return min(low, high), low + high, -v

        pivot = max(iter_bits(selected), key=key)
        children = (selected & ~down[pivot], selected & ~up[pivot])
        selected = max(children, key=lambda mask: (mask.bit_count(), mask))
        offset = 0
    # The input convention reserves a chain-length field for the independent
    # generator-chain transfer solver. The Hasse bag solver needs no chain.
    with args.output.open("w", encoding="ascii", newline="\n") as out:
        out.write(f"{q} {selected.bit_count()} {offset} 0\n")
        for v in iter_bits(selected):
            out.write(f"{coords[v]}\n")


if __name__ == "__main__":
    main()
