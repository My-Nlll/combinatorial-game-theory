"""Compare the two C++ counters with literal subset enumeration on five points."""
from itertools import combinations
from pathlib import Path
import subprocess
import tempfile

from compute.restart_exact.solve_campaign import field
from compute.restart_exact.verify_leaf_totals import build, frontier_input


def main():
    size = 5
    edges = list(combinations(range(size), 2))
    distinct = set()
    for pattern in range(1 << len(edges)):
        down = [1 << v for v in range(size)]
        for k, (lo, hi) in enumerate(edges):
            if pattern >> k & 1:
                down[hi] |= down[lo]
        distinct.add(tuple(down))
    frontier_cases = []
    answers = []
    with tempfile.TemporaryDirectory(prefix="day-four-small-") as scratch:
        folder = Path(scratch)
        bag = build("ideal_bag_dp", None, folder, ["-DG4_CHECK_COUNTS"])
        frontier = build("canonical_frontier", None, folder)
        source = folder / "input.txt"
        for down in sorted(distinct):
            expected = sum(all(not (s >> v & 1) or down[v] & s == down[v]
                               for v in range(size)) for s in range(1 << size))
            source.write_text("0 5 0 0\n" + "\n".join(map(str, down)) + "\n", encoding="ascii")
            raw = subprocess.check_output([str(bag), str(source), "100000", "fill", "hybrid"], text=True)
            if " complete " not in raw or field(raw, "a_H") != expected:
                raise ArithmeticError(f"bag discrepancy on {down}")
            frontier_cases.append(frontier_input((1 << size) - 1, down, down))
            answers.append(expected)
        raw = subprocess.check_output([str(frontier), "256"], text=True, input="".join(frontier_cases))
        observed = [int(line.rsplit("ans=", 1)[1]) for line in raw.splitlines()]
        if observed != answers or len(answers) != 357:
            raise ArithmeticError("frontier or naturally labelled poset census mismatch")
    print("PASS 357 naturally labelled five-point posets, 32 subsets each, both C++ counters.")


if __name__ == "__main__":
    main()
