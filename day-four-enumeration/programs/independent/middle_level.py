"""Certify that the central rank is not the largest rank of G4."""

import gzip
import json
from functools import lru_cache
from math import comb
from pathlib import Path
import sys

from order import Order, bits, union


ROOT = Path(__file__).resolve().parents[2]


def archive_inputs():
    order = Order()
    old_points = sum(1 << j for j in order.generators[:22])
    for i, coord in enumerate(order.coords):
        profile_rank = (22 + (order.down[i] & old_points).bit_count()
                        - (order.up[i] & old_points).bit_count())
        if profile_rank != coord.bit_count():
            raise ArithmeticError("comparison-profile rank differs on day three")
    with gzip.open(ROOT / "evidence/independent/run/results.json.gz", "rt") as stream:
        data = json.load(stream)
    if order.coords != data["coordinates"]:
        raise ValueError("archive coordinate order differs")
    return data, order.down, order.neg, order.forced


def original_inputs():
    sys.path.insert(0, str(ROOT / "programs"))
    from compute.common import INTERFACE, STORAGE, read_json, read_order

    down, _ = read_order(STORAGE / "inputs/g3_order.bin")
    neg = read_json(INTERFACE / "structure.json")["symmetry"]["negation"]
    # A nonbottom point is join-irreducible iff its strict ideal is principal.
    principal = set(down)
    generators = [i for i, mask in enumerate(down) if (mask ^ (1 << i)) in principal]
    forced = [union(down[i] for i in generators if mask & (1 << i)) for mask in down]
    data = read_json(ROOT / "evidence/full-s818/exact-results.json")
    return data, down, neg, forced


def certificate(data, down, neg, forced):
    n = len(down)
    mass = list(map(int, data["join_masses"]))
    bottom, = (i for i, mask in enumerate(down) if mask == 1 << i)
    mass[bottom] += 1  # assign the empty ideal to the lattice bottom
    low = [mask.bit_count() for mask in forced]
    high = [mask.bit_count() for mask in down]

    @lru_cache(maxsize=32768)
    def size_cap(i, first, last):
        # Every ideal of this type contains the forced set. Count arbitrary
        # subsets of the remaining points in the given cardinality range.
        available = high[i] - low[i]
        choices = 0
        for size in range(first - low[i], last - low[i] + 1):
            choices += comb(available, size)
            if choices >= mass[i]:
                return mass[i]
        return choices

    middle_upper = total = boxes = overlapping = 0
    largest_mass = 0
    largest_boxes = []
    for t in range(n):
        for q in bits(down[neg[t]]):
            weight = mass[q] * mass[t]
            total += weight
            boxes += 1
            if weight >= largest_mass:
                if weight > largest_mass:
                    largest_boxes.clear()
                largest_mass = weight
                largest_boxes.append((n + low[q] - high[t], n + high[q] - low[t]))
            first, last = max(low[q], low[t]), min(high[q], high[t])
            if first <= last:
                overlapping += 1
                middle_upper += size_cap(q, first, last) * size_cap(t, first, last)

    if total != int(data["g4"]):
        raise ArithmeticError("the boxes do not sum to the archived game count")
    largest_lower = (total + 2*n) // (2*n+1)
    if middle_upper >= largest_lower:
        raise ArithmeticError("bounds did not separate the middle and largest levels")
    localized_lower = [(largest_mass + end-start) // (end-start+1)
                       for start, end in sorted(largest_boxes)]
    return dict(total=total, levels=2*n+1, middle_rank=n, boxes=boxes,
                boxes_with_overlapping_sizes=overlapping, middle_upper=middle_upper,
                largest_level_lower=largest_lower, largest_box_size=largest_mass,
                largest_box_rank_ranges=sorted(largest_boxes),
                largest_level_lower_in_each_range=localized_lower)


if __name__ == "__main__":
    fresh = certificate(*archive_inputs())
    original = certificate(*original_inputs())
    if fresh != original:
        raise ArithmeticError("certificates differ in the two archive labellings")
    print(json.dumps(fresh, indent=2))
