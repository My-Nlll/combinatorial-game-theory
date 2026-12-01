"""Replay the day-four geometry certificate from the published day-three forms."""
from functools import cache
import gzip
import json
from collections import Counter
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "day-four-enumeration" / "programs" / "independent"
sys.path.insert(0, str(SHARED))
from order import FORMS, Order, bits, external_forms, le, union


@cache
def companion_form(game):
    zero = ((), ())
    above, below = le(zero, game), le(game, zero)
    if above and below:
        return (zero,), (zero,)
    left, right = (tuple(companion_form(x) for x in side) for side in game)
    return ((zero,) + left if above else left, (zero,) + right if below else right)


def orbit_order(order):
    forms = external_forms()
    by_id = dict(zip(order.published_ids, forms))
    generators = [by_id[i] for i in order.generators]
    tau = [None] * order.n
    for i, form in by_id.items():
        image = companion_form(form)
        coord = sum(1 << k for k, g in enumerate(generators) if le(g, image))
        j = order.ids[coord]
        other = by_id[j]
        if not (le(image, other) and le(other, image)):
            raise ValueError("companion form differs from its catalogue entry")
        tau[i] = j
    for i, j in enumerate(tau):
        if (tau[j] != i or order.neg[j] != tau[order.neg[i]]
                or union(1 << tau[k] for k in bits(order.down[i])) != order.down[j]):
            raise ValueError("invalid companion automorphism")
    orbits = [(i, j) for i, j in enumerate(tau) if i < j]
    pair_masks = [(1 << i) | (1 << j) for i, j in orbits]
    rows = []
    for k, (i, j) in enumerate(orbits):
        below = order.down[i] & order.down[j]
        rows.append((1 << k) | union(1 << a for a, mask in enumerate(pair_masks) if mask & below == mask))
    scopes = [union(1 << k for k, mask in enumerate(pair_masks) if below & mask) for below in order.down]
    return tau, orbits, rows, scopes


def read_partitions(records, down, scopes):
    if len(records) != len(scopes):
        raise ValueError("missing scope")
    partitions = []
    for row, scope in zip(records, scopes):
        covered = 0
        chains = []
        for chain in row:
            mask = 0
            if not chain:
                raise ValueError("empty chain")
            for v in chain:  # Increasing IDs give a linear extension in both orders.
                bit = 1 << v
                if mask & ~down[v] or covered & bit or not scope & bit:
                    raise ValueError("invalid member of a chain partition")
                mask |= bit
                covered |= bit
            chains.append(mask)
        if covered != scope:
            raise ValueError("incomplete cover")
        partitions.append(chains)
    return partitions


def transversals(domains, down):
    """Enumerate every antichain meeting each chain in the partition."""
    up = [0] * len(down)
    for i, row in enumerate(down):
        for j in bits(row):
            up[j] |= 1 << i
    comp = [a | b for a, b in zip(down, up)]
    def visit(choices, chosen):
        if not choices:
            yield chosen
            return
        choices = sorted(choices, key=int.bit_count)
        for v in bits(choices[0]):
            allowed = [chain & ~comp[v] for chain in choices[1:]]
            if all(allowed):
                yield from visit(allowed, chosen | (1 << v))
    yield from visit(domains, 0)


def orientations(axes, scope, orbits, order):
    """Return all intervals of ideals splitting the specified orbits."""
    def visit(included, excluded):
        while not included & excluded:
            undecided = None
            before = included, excluded
            for k in bits(axes):
                i, j = orbits[k]
                if (included >> i | excluded >> j) & 1:
                    take, skip = i, j
                elif (included >> j | excluded >> i) & 1:
                    take, skip = j, i
                else:
                    undecided = (i, j)
                    continue
                included |= order.down[take]
                excluded |= order.up[skip]
            if before != (included, excluded):
                continue
            if undecided is None:
                yield included, order.all ^ excluded
            else:
                i, j = undecided
                yield from visit(included | order.down[i], excluded | order.up[j])
                yield from visit(included | order.down[j], excluded | order.up[i])
            return
    yield from visit(0, order.all ^ scope)


def verify():
    order = Order()
    tau, orbits, orbit_down, scopes = orbit_order(order)
    with gzip.open(HERE / "chain-partitions.json.gz", "rt", encoding="utf8") as stream:
        cert = json.load(stream)
    ordinary = read_partitions(cert["principal_ideals"], order.down, order.down)
    orbit_parts = read_partitions(cert["orbit_scopes"], orbit_down, scopes)

    def upper(parts):
        return [len(row) + len(parts[order.neg[i]]) for i, row in enumerate(parts)]

    dimension = max(scores := upper(ordinary))
    winning = [i for i, v in enumerate(scores) if v == dimension]
    axes_by_scope = {i: list(transversals(ordinary[i], order.down)) for i in winning}
    cube_axes = set()
    for i in winning:
        for a in axes_by_scope[i]:
            for b in axes_by_scope[order.neg[i]]:
                top = union(1 << order.neg[j] for j in bits(b))
                cube_axes.add((a, top))
    if not cube_axes or any(a.bit_count()+b.bit_count()!=dimension for a,b in cube_axes):
        raise ValueError("dimension bound lacks a matching witness")

    longitude = max(scores := upper(orbit_parts))
    tight = [i for i, v in enumerate(scores) if v == longitude]
    alternatives = {}
    for i in tight:
        axes, = transversals(orbit_parts[i], orbit_down)
        alternatives[i] = list(orientations(axes, order.down[i], orbits, order))
        if any(lo != hi for lo, hi in alternatives[i]):
            raise ValueError("a surviving orientation leaves unresolved memberships")
    profiles = set()
    feasible = []
    for i in tight:
        if alternatives[i] and alternatives[order.neg[i]]:
            feasible.append(i)
        for a, b in alternatives[i]:
            for c, d in alternatives[order.neg[i]]:
                profiles.add((a, c))
    names = dict(zip(order.published_ids, FORMS.read_text(encoding="ascii").splitlines()))
    old = [i for i in range(order.n) if (order.down[i], order.down[order.neg[i]]) in profiles]
    if len(old) != len(profiles) or len(old) != 2 or tau[old[0]] != old[1]:
        raise ValueError("extremizers do not form a single old companion orbit")
    @cache
    def height(form):
        return 1 + max((height(g) for side in form for g in side), default=-1)
    forms = dict(zip(order.published_ids, external_forms()))
    for i in old:
        a, b = order.down[i], order.down[order.neg[i]]
        def splits(mask):
            return sum(((mask >> x) ^ (mask >> y)) & 1 for x,y in orbits)
        if splits(a)+splits(b) != longitude or order.neg[i] != i or height(forms[i]) != 3:
            raise ValueError("invalid witness or central rank")
    cases = Counter((order.coords[i].bit_count(), len(orbit_parts[i]),
                     len(orbit_parts[order.neg[i]]), len(alternatives[i]),
                     len(alternatives[order.neg[i]])) for i in tight)
    ranks = [order.coords[i].bit_count() for i in winning]
    return dict(day_three_points=order.n, two_point_orbits=len(orbits),
                order_dimension=dimension, maximizing_separator_ranks=ranks,
                principal_widths=[len(ordinary[i]) for i in winning],
                maximum_antichains_per_principal_ideal=[len(axes_by_scope[i]) for i in winning],
                boolean_intervals=len(cube_axes), maximum_longitude=longitude,
                tight_separators=len(tight), feasible_separators=len(feasible),
                orientation_table=[[*row, count] for row, count in sorted(cases.items())],
                extremizer_forms=[names[i] for i in old], extremizer_ranks=[order.n]*len(old))


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
