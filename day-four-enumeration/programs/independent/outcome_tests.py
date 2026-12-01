"""Outcome tests, day-five longitudes, and the fixed games closest to h."""
from collections import Counter
from functools import cache
import gzip
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from geometry import ROOT, Order, bits, companion, widths
from order import FORMS


def outcome(above, below):
    return ("N", "L", "R", "P")[int(above)+2*int(below)]


def probe_counts(order, tau, data, zero, down_game):
    f = list(map(int, data["join_masses"]))
    bottom = order.ids[0]
    f[bottom] += 1
    principal = list(map(int, data["D"]))

    # The singleton profile (down q, down t) has two-sided class tests if
    # q and t are join-irreducible in the preceding-day lattice.
    if any(x not in order.generators for x in (zero, down_game, tau[zero], tau[down_game])):
        raise ValueError("probe is not join-irreducible")
    if not (order.down[order.neg[down_game]] >> zero) & 1:
        raise ValueError("incompatible endpoints")

    @cache
    def below(q, t):
        return sum(f[v]*principal[order.ids[order.coords[q] & order.coords[order.neg[v]]]]
                   for v in bits(order.up[t]))

    def one_side(q, t):
        meet = order.ids[order.coords[q] & order.coords[tau[q]]]
        join = order.ids[order.coords[t] | order.coords[tau[t]]]
        return below(q, t)-below(meet, join)

    fifth = one_side(zero, down_game)+one_side(down_game, zero)
    star = tau[zero]
    table = Counter()
    # Independently test class endpoints directly instead of evaluating the cumulative sums.
    difference = 0
    for r, row in enumerate(order.down):
        v = order.neg[r]
        v_down = order.down[v]
        for u in bits(row):
            u_down = order.down[u]
            weight = f[u]*f[v]
            left = outcome((u_down >> zero) & 1, (v_down >> zero) & 1)
            right = outcome((u_down >> star) & 1, (v_down >> star) & 1)
            table[left, right] += weight
            for q, t in ((zero, down_game), (down_game, zero)):
                if ((order.down[q] >> u) & (v_down >> t) & 1 and
                        not ((order.down[tau[q]] >> u) & (v_down >> tau[t]) & 1)):
                    difference += weight
    changed = sum(w for (a, b), w in table.items() if a != b)
    zero_long = 2 * (table["L", "N"]+table["P", "N"])
    if (difference != fifth or zero_long != 2*one_side(zero, zero)
            or changed != 2*zero_long-2 or sum(table.values()) != int(data["g4"])):
        raise ArithmeticError("outcome tests disagree with the profile sums")
    return dict(outcome_table={a: {b: table[a, b] for b in "LRNP"} for a in "LRNP"},
                outcomes_changed=changed, longitude_five_zero=zero_long,
                longitude_five_interval_0_up=fifth)


def closest_fixed(order, h, other):
    # In the old game's ideal difference the upper-copy indices lie in S and
    # the lower-copy indices in T. Compatible antichain pairs satisfy b <= t.
    s = order.down[h] & ~order.down[other]
    t = order.up[other] & ~order.up[h]
    scopes = {t} | {s & order.down[i] for i in bits(s)} | {t & order.up[i] for i in bits(s)}
    masks = sorted(scopes)
    payload = "".join(f"{i} {order.payload(m)}" for i, m in enumerate(masks))
    source = ROOT / "programs/compute/restart_exact/ideal_bag_dp.cpp"
    with TemporaryDirectory(prefix="day4-test-") as work:
        exe = Path(work) / ("counter.exe" if os.name == "nt" else "counter")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-O3", "-DG4_CHECK_COUNTS",
                        str(source), "-o", str(exe)], check=True, creationflags=flags)
        lines = subprocess.check_output([str(exe), "--stream"], input=payload, text=True,
                                       creationflags=flags).splitlines()
    counts = {}
    for line in lines:
        i, value, _ = map(int, line.split())
        counts[masks[i]] = value
    masses = {}
    total = counts[t]
    for i in bits(s):
        below = (s & order.down[i]) ^ (1 << i)
        mass = counts[s & order.down[i]]-1-sum(masses[j] for j in bits(below))
        if mass <= 0:
            raise ArithmeticError("invalid mass on the ideal difference")
        masses[i] = mass
        total += mass*counts[t & order.up[i]]
    return total


def adaptive_bound(order):
    first = set(order.generators) | {order.neg[j] for j in order.generators}
    mask = sum(1 << i for i in first)
    scopes = [d & ~k & ~mask for d, k in zip(order.down, order.forced)]
    with TemporaryDirectory(prefix="day4-search-") as work:
        exe = Path(work) / ("width.exe" if os.name == "nt" else "width")
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++17", "-O3",
                        str(Path(__file__).with_name("geometry_width.cpp")), "-o", str(exe)],
                       check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        covers = widths(exe, order.down, scopes, emit=True)
    # A chain of length l has l+1 possible prefixes. Its reporting order
    # is immaterial, as its vertices can be sorted in their induced order.
    cost = [sum(chain.bit_count().bit_length() for chain in cover) for cover in covers]
    tail = max(cost[u]+cost[order.neg[r]] for r in range(order.n) for u in bits(order.down[r]))
    return dict(initial_tests=len(first), additional_tests_at_most=tail, total_at_most=len(first)+tail)


def main():
    order = Order()
    tau = companion(order)
    names = dict(zip(FORMS.read_text(encoding="ascii").splitlines(), order.published_ids))
    h = names["{0,{1|0}|0,{0|-1}}"]
    other = tau[h]
    def compare(x, test):
        return outcome((order.down[x] >> test) & 1, (order.up[x] >> test) & 1)
    distinct = sum(compare(h, t) != compare(other, t) for t in range(order.n))
    if distinct != 418:
        raise ArithmeticError("day-three probes do not recover the extremal distance")
    with gzip.open(ROOT/"evidence/independent/run/results.json.gz", "rt") as stream:
        result = probe_counts(order, tau, json.load(stream), names["0"], names["{*|0}"])
    print(json.dumps(dict(**result, tests_distinguishing_h=distinct, adaptive_search=adaptive_bound(order),
                          nearest_companion_fixed=closest_fixed(order, h, other)), indent=2))


if __name__ == "__main__":
    main()
