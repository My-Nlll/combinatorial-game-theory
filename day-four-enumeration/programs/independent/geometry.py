"""Reproduce dimension, maximum longitude, Boolean intervals and a rank-band bound."""
from collections import Counter
from functools import cache
from itertools import combinations
import gzip
import json
from math import comb
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from middle_level import ROOT, original_inputs
from order import Order, bits, external_forms, le, next_small_day, union
from outcomes import small_day_masses
from traces import companion


def widths(binary, rows, scopes, emit=False):
    n = len(rows)
    lines = [f"{n} {len(scopes)} {int(emit)}"]
    lines.extend(format(m, f"0{n}b") for group in (rows, scopes) for m in group)
    result = subprocess.check_output([str(binary)], input="\n".join(lines)+"\n", text=True,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    answers = [row.split() for row in result.splitlines()]
    if len(answers) != len(scopes):
        raise ValueError("incomplete width certificates")
    if not emit:
        return [int(w) for w, in answers]
    covers = []
    for width, *chains in answers:
        if len(chains) != int(width):
            raise ValueError("incomplete chain partition")
        covers.append([sum(1 << int(i) for i in chain.split(",")) for chain in chains])
    return covers


def largest_antichains(chains, comparable):
    # A maximum antichain must take exactly one point on every chain.
    while True:
        reduced = [sum(1 << i for i in bits(chain)
                       if all(c == chain or c & ~comparable[i] for c in chains))
                   for chain in chains]
        if reduced == chains:
            break
        chains = reduced

    def sort_key(m):
        return m.bit_count(), m

    def enumerate_choices(domains, chosen):
        if not domains:
            yield chosen
            return
        for i in bits(domains[0]):
            remaining = sorted((m & ~comparable[i] for m in domains[1:]), key=sort_key)
            yield from enumerate_choices(remaining, chosen | (1 << i))

    return tuple(enumerate_choices(sorted(chains, key=sort_key), 0))


def cube_geometry(down, up, neg, forced, maximum, dimension):
    n = len(down)
    full = (1 << n)-1
    generators = down + [(down[i] << n) | (full ^ up[i]) for i in range(n)]
    cubes = []
    certificates = set()
    cell_faces = Counter()
    for q, lower_choices in maximum.items():
        cell_bottom = (forced[q] << n) | (full ^ up[q])
        fixed_filter = sum(1 << neg[i] for i in bits(forced[neg[q]]))
        cell_top = (down[q] << n) | (full ^ fixed_filter)
        for lower in lower_choices:
            for opposite in maximum[neg[q]]:
                upper = sum(1 << neg[i] for i in bits(opposite))
                axes = (lower << n) | upper
                if axes.bit_count() != dimension or axes in certificates:
                    raise ArithmeticError("duplicate or undersized cube")
                if any((generators[i] & axes) != 1 << i for i in bits(axes)):
                    raise ArithmeticError("comparable cube axes")
                certificates.add(axes)
                top = union(generators[i] for i in bits(axes))
                bottom = top ^ axes
                cubes.append((q, bottom, top))
                lo, hi = bottom | cell_bottom, top & cell_top
                cell_faces[-1 if lo & ~hi else (hi ^ lo).bit_count()] += 1
    same, across, meet = [], [], []
    for (q, a, b), (r, c, d) in combinations(cubes, 2):
        distance = (a & ~d).bit_count() + (c & ~b).bit_count()
        (same if q == r else across).append(distance)
        if distance == 0:
            meet.append((b & d).bit_count() - (a | c).bit_count())
    ranges = sorted((min(a.bit_count() for q, a, b in cubes if q == i),
                     max(b.bit_count() for q, a, b in cubes if q == i)) for i in maximum)
    return dict(count=len(cubes), diagonal_cell_face_dimensions=sorted(cell_faces.items()),
                intersecting_same_separator=same.count(0),
                total_same_separator=len(same), intersection_dimensions=sorted(set(meet)),
                min_distance_across_separators=min(across), rank_ranges=ranges)


@cache
def companion_form(game):
    zero = (), ()
    above, below = le(zero, game), le(game, zero)
    if above and below:
        return (zero,), (zero,)
    left, right = (tuple(companion_form(x) for x in side) for side in game)
    return ((zero,)+left if above else left, (zero,)+right if below else right)


def split_intervals(pairs, axes, scope, down, up):
    """Interval endpoints of ideals in scope that split every orbit in axes."""
    endpoints = [pairs[i] for i in bits(axes)]
    full = (1 << len(down))-1

    def visit(inside, outside):
        while not inside & outside:
            prev = inside, outside
            choice = None
            for i, j in endpoints:
                if ((inside >> i) | (outside >> j)) & 1:
                    take, skip = i, j
                elif ((inside >> j) | (outside >> i)) & 1:
                    take, skip = j, i
                else:
                    choice = i, j
                    continue
                inside |= down[take]
                outside |= up[skip]
            if prev == (inside, outside):
                if choice is None:
                    yield inside, full ^ outside
                else:
                    i, j = choice
                    yield from visit(inside | down[i], outside | up[j])
                    yield from visit(inside | down[j], outside | up[i])
                return

    yield from visit(0, full ^ scope)


def longitude_bounds(binary, down, neg, tau, classify=False):
    pairs = [(i, j) for i, j in enumerate(tau) if i < j]
    if any(tau[tau[i]] != i or neg[tau[i]] != tau[neg[i]] for i in range(len(down))):
        raise ValueError("invalid companion or negation")
    orbit_rows = []
    for k, (i, j) in enumerate(pairs):
        below_both = down[i] & down[j]
        strict = sum(1 << a for a, (x, y) in enumerate(pairs)
                     if (below_both >> x) & (below_both >> y) & 1)
        orbit_rows.append(strict | (1 << k))
    scopes = [sum(1 << k for k, (i, j) in enumerate(pairs) if ((m >> i) | (m >> j)) & 1)
              for m in down]
    caps = widths(binary, orbit_rows, scopes)
    split = [sum(((m >> i) ^ (m >> j)) & 1 for i, j in pairs) for m in down]
    upper = max(caps[i]+caps[j] for i, j in enumerate(neg))
    witnesses = [i for i, j in enumerate(neg) if split[i]+split[j] == upper]
    if not witnesses:
        raise ArithmeticError("orbit-chain bound has no matching principal witness")
    if not classify:
        return upper, witnesses, {}
    tight = [i for i, j in enumerate(neg) if caps[i]+caps[j] == upper]
    def transpose(rows):
        return [sum(1 << i for i, m in enumerate(rows) if (m >> j) & 1) for j in range(len(rows))]
    up = transpose(down)
    comparable = [d | u for d, u in zip(orbit_rows, transpose(orbit_rows))]
    partitions = widths(binary, orbit_rows, [scopes[i] for i in tight], emit=True)
    choices = {}
    for q, partition in zip(tight, partitions):
        axes, = largest_antichains(partition, comparable)
        choices[q] = list(split_intervals(pairs, axes, down[q], down, up))
    profiles = set()
    for q in tight:
        for a, b in choices[q]:
            for c, d in choices[neg[q]]:
                if a != b or c != d:
                    raise ArithmeticError("nontrivial interval of longitude maximizers")
                profiles.add((a, c))
    if profiles != {(down[q], down[neg[q]]) for q in witnesses}:
        raise ArithmeticError("extremal profiles differ from old witnesses")
    return upper, witnesses, dict(count=len(profiles), tight_separators=len(tight),
                                  feasible_separators=sum(bool(choices[q] and choices[neg[q]]) for q in tight))


def analyze(binary, data, down, neg, forced, tau):
    n = len(down)
    up = [sum(1 << neg[i] for i in bits(down[j])) for j in neg]
    comparable = [x | y for x, y in zip(down, up)]
    w = widths(binary, down, down)
    dimension = max(w[i]+w[j] for i, j in enumerate(neg))
    winners = [i for i, j in enumerate(neg) if w[i]+w[j] == dimension]
    winner_mask = sum(1 << i for i in winners)
    for i in winners:
        for j in bits((up[i] & winner_mask) ^ (1 << i)):
            if not up[i] & down[j] & ~winner_mask:
                raise ValueError("a maximum-width pair could have multiple separators")
    covers = widths(binary, down, [down[i] for i in winners], emit=True)
    maximum = {q: largest_antichains(chains, comparable) for q, chains in zip(winners, covers)}
    counts = {q: len(choices) for q, choices in maximum.items()}
    cubes = cube_geometry(down, up, neg, forced, maximum, dimension)
    longitude, longitude_witness, extreme = longitude_bounds(binary, down, neg, tau, classify=True)

    mass = list(map(int, data["join_masses"]))
    bottom, = (q for q in range(n) if down[q] == 1 << q)
    mass[bottom] += 1
    low, high = ([m.bit_count() for m in rows] for rows in (forced, down))
    radius = 60
    residual_width = widths(binary, down, [u & ~l for u, l in zip(down, forced)])
    @cache
    def size_cap(slack, axes):
        return comb(slack+axes, axes)
    middle = band = total = peak = 0
    outer_radius = 1016
    inside_outer = 0
    peak_pairs = set()
    full_dimension_cells = set()
    for r in range(n):
        t = neg[r]
        for q in bits(down[r]):
            weight = mass[q]*mass[t]
            axes = residual_width[q]+residual_width[t]
            if axes == dimension:
                full_dimension_cells.add((q, r))
            total += weight
            if weight >= peak:
                if weight > peak:
                    peak_pairs.clear()
                peak_pairs.add((q, r))
                peak = weight
            centre_slack = min(high[q]-low[t], high[t]-low[q])
            if centre_slack >= 0:
                middle += min(weight, size_cap(centre_slack, axes))
            slack = radius + centre_slack
            if slack >= 0:
                band += min(weight, size_cap(slack, axes))
            if max(high[q]-low[t], high[t]-low[q]) <= outer_radius:
                inside_outer += weight
    if (total != int(data["g4"]) or peak_pairs != {(q, q) for q in winners}
            or peak_pairs != full_dimension_cells):
        raise ArithmeticError("the total or the extremal cells differ")
    rank_count = 2*(outer_radius-radius)
    width_lower = (inside_outer-band+rank_count-1) // rank_count
    report = dict(dimension=dimension, largest_boolean_intervals=cubes,
                  maximal_separators=sorted((w[q], w[neg[q]], counts[q], counts[neg[q]]) for q in winners),
                  full_dimension_cells=len(full_dimension_cells), mass_per_maximizing_cell=peak,
                  total=total, maximum_longitude=longitude, longitude_extremizers=extreme,
                  number_of_old_witnesses=len(longitude_witness),
                  old_witness_ranks=sorted(n+high[q]-high[neg[q]] for q in longitude_witness),
                  middle_rank_upper=middle, central_band_radius=radius, central_band_upper=band,
                  outer_radius=outer_radius, inside_outer_at_least=inside_outer,
                  width_at_least=width_lower)
    return report, longitude_witness


def check_earlier_days(binary, order, tau, forms):
    zero = order.generators[0]
    first = [next(i for i, f in forms.items() if le(f, g) and le(g, f))
             for g in next_small_day([((), ())])]
    days = [[zero], first, order.generators[:22], list(range(order.n))]
    reports = []
    for day, (old, new) in enumerate(zip(days, days[1:]), 1):
        rows = [sum(1 << k for k, j in enumerate(old) if (order.down[i] >> j) & 1) for i in old]
        neg = [old.index(order.neg[i]) for i in old]
        w = widths(binary, rows, rows)
        scores = [w[i]+w[j] for i, j in enumerate(neg)]
        dimension = max(scores)
        winners = {(i, i) for i, score in enumerate(scores) if score == dimension}
        # Directly enumerate the ideals of the current day's join-irreducibles.
        mask = sum(1 << i for i in new)
        principal = {order.down[i] & mask for i in new}
        generators = sum(1 << i for i in new
                         if ((order.down[i] & mask) ^ (1 << i)) in principal)
        ideals = {i: order.down[i] & generators for i in new}
        if len(set(ideals.values())) != len(new):
            raise ArithmeticError("nonunique ideal coordinates")
        direct = max(sum((order.up[j] & m) == (1 << j) for j in bits(m)) for m in ideals.values())
        longitudes = {i: (ideals[tau[i]] & ~m).bit_count() for i, m in ideals.items()}
        longitude = max(longitudes.values())
        maximizing_ranks = sorted(ideals[i].bit_count() for i, v in longitudes.items()
                                  if v == longitude)
        if dimension != direct:
            raise ArithmeticError("small-day dimension mismatch")
        if day >= 2:
            upper, _, _ = longitude_bounds(binary, rows, neg, [old.index(tau[i]) for i in old])
            if upper != longitude:
                raise ArithmeticError("small-day longitude mismatch")
        masses = small_day_masses(old, rows)
        masses[next(i for i, m in enumerate(rows) if m == 1 << i)] += 1
        weights = {(q, r): masses[q]*masses[neg[r]] for r, row in enumerate(rows) for q in bits(row)}
        peak = max(weights.values())
        peaks = {pair for pair, value in weights.items() if value == peak}
        reports.append(dict(day=day, dimension=dimension, maximum_longitude=longitude,
                            middle_rank=len(old), longitude_maximizer_ranks=maximizing_ranks,
                            width_winners=len(winners), heaviest_cells=len(peaks),
                            common_cells=len(winners & peaks)))
    return reports


def main():
    order = Order()
    tau = companion(order)
    forms = {q: g for q, g in zip(order.published_ids, external_forms())}
    for i, g in forms.items():
        other, recursive = forms[tau[i]], companion_form(g)
        if not (le(other, recursive) and le(recursive, other)):
            raise ArithmeticError("the generator symmetry differs from Siegel's companion")
    with gzip.open(ROOT / "evidence/independent/run/results.json.gz", "rt") as stream:
        data = json.load(stream)
    if order.coords != data["coordinates"]:
        raise ValueError("coordinate order differs")
    sys.path.insert(0, str(ROOT / "programs"))
    from compute.common import INTERFACE, read_json
    original_tau = read_json(INTERFACE / "structure.json")["symmetry"]["companion"]
    with TemporaryDirectory(prefix="day4-geometry-") as folder:
        binary = Path(folder) / ("width.exe" if os.name == "nt" else "width")
        subprocess.run([os.environ.get("CXX", "g++"), "-O3", "-std=c++17",
                        str(Path(__file__).with_name("geometry_width.cpp")), "-o", str(binary)],
                       check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        earlier = check_earlier_days(binary, order, tau, forms)
        fresh, witnesses = analyze(binary, data, order.down, order.neg, order.forced, tau)
        original, _ = analyze(binary, *original_inputs(), original_tau)
    if original != fresh:
        raise ArithmeticError("the two archive labellings disagree")
    if (any(order.neg[q] != q for q in witnesses)
            or {tau[q] for q in witnesses} != set(witnesses)):
        raise ArithmeticError("the old longitude witnesses have unexpected symmetries")
    names = (ROOT / "evidence/independent/input/games.txt").read_text(encoding="ascii").splitlines()
    name = dict(zip(order.published_ids, names))
    print(json.dumps(dict(**fresh, old_witness_forms=[name[q] for q in witnesses],
                          earlier_days=earlier), indent=2))


if __name__ == "__main__":
    main()
