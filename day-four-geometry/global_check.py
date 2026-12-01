"""Check order dimension, maximum cubes and longitude directly on all generators."""
from collections import deque
from pathlib import Path
import sys

from ortools.graph.python import max_flow
from ortools.sat.python import cp_model

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "day-four-enumeration" / "programs" / "independent"))
from order import Order, bits, union
from traces import companion


def lower_covers(down):
    # The two copies together are numbered in a linear extension.
    covers = []
    for i, row in enumerate(down):
        if row.bit_length() != i+1:
            raise ValueError("expected topological vertex labels")
        remaining = row ^ (1 << i)
        neighbors = []
        while remaining:
            j = remaining.bit_length()-1
            neighbors.append(j)
            remaining &= ~down[j]
        covers.append(neighbors)
    return covers


def chain_partition(down, covers):
    # A unit starting at i may be matched to any strict predecessor by sending
    # it along cover edges. Shared transit arcs have unrestricted capacity.
    n = len(down)
    source, sink = 2*n, 2*n+1
    flow = max_flow.SimpleMaxFlow()
    for i, pred in enumerate(covers):
        flow.add_arc_with_capacity(source, i, 1)
        flow.add_arc_with_capacity(n+i, sink, 1)
        for j in pred:
            flow.add_arc_with_capacity(i, n+j, 1)
            flow.add_arc_with_capacity(n+i, n+j, n)
    if flow.solve(source, sink) != flow.OPTIMAL:
        raise ArithmeticError("incomplete matching")
    outgoing = [[] for _ in range(2*n)]
    for arc in range(flow.num_arcs()):
        start = flow.tail(arc)
        amount = flow.flow(arc)
        if start != source and amount:
            outgoing[start].append([flow.head(arc), amount])
    successor = [-1]*n
    for i in range(n):
        if outgoing[i]:
            vertex = i
            while True:
                edge = outgoing[vertex][-1]
                end = edge[0]
                edge[1] -= 1
                if edge[1] == 0:
                    outgoing[vertex].pop()
                if end == sink:
                    successor[i] = vertex-n
                    break
                vertex = end
    starts = set(range(n)) - set(successor)
    chains = []
    for vertex in sorted(starts):
        chain = 0
        while vertex != -1:
            index = int(vertex)
            chain |= 1 << index
            vertex = successor[index]
            if vertex != -1 and not (down[index] >> vertex) & 1:
                raise ArithmeticError("invalid chain edge")
        chains.append(chain)
    if sum(c.bit_count() for c in chains) != n or union(chains).bit_count() != n:
        raise ArithmeticError("incomplete chain partition")
    return chains


def transversals(domains, comparable):
    # Every maximum antichain chooses one member of each chain. Remove choices
    # without support on another chain, then branch on a smallest undecided chain.
    domains = list(domains)
    pending = deque(range(len(domains)))
    while pending:
        i = pending.popleft()
        candidates = domains[i]
        if not candidates:
            return
        for j, other in enumerate(domains):
            if i == j:
                continue
            reduced = sum(1 << x for x in bits(other) if candidates & ~comparable[x])
            if reduced != other:
                domains[j] = reduced
                pending.append(j)
    remaining = [(m.bit_count(), i) for i, m in enumerate(domains) if m.bit_count() > 1]
    if not remaining:
        yield union(domains)
        return
    _, i = min(remaining)
    for vertex in bits(domains[i]):
        branch = domains.copy()
        branch[i] = 1 << vertex
        yield from transversals(branch, comparable)


def maximum_longitude(order, down, covers):
    # The ideal inequalities are imposed on covers of the whole generator order.
    model = cp_model.CpModel()
    member = [model.new_bool_var("") for _ in down]
    for i, pred in enumerate(covers):
        for j in pred:
            model.add_implication(member[i], member[j])
    tau = companion(order)
    split = []
    for offset in (0, order.n):
        for i, j in enumerate(tau):
            if i >= j:
                continue
            a, b = member[offset+i], member[offset+j]
            diff = model.new_bool_var("")
            model.add_abs_equality(diff, a-b)
            # Splitting this pair forces inclusion of its meet and exclusion of
            # its join within this copy of the preceding-day lattice.
            lo = offset + order.ids[order.coords[i] & order.coords[j]]
            hi = offset + order.ids[order.coords[i] | order.coords[j]]
            model.add(diff <= member[lo]-member[hi])
            split.append(diff)
    model.maximize(sum(split))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 4
    if solver.solve(model) != cp_model.OPTIMAL:
        raise ArithmeticError("longitude optimization incomplete")
    ideal = sum(1 << i for i, var in enumerate(member) if solver.value(var))
    if any(down[i] & ~ideal for i in bits(ideal)):
        raise ArithmeticError("longitude witness is not an ideal")
    value = sum(solver.value(s) for s in split)
    if value != solver.best_objective_bound:
        raise ArithmeticError("integer witness and objective bound disagree")
    orbit_count = 0
    for q, t in enumerate(tau):
        if q >= t:
            continue
        first = (order.down[q] << order.n) | (order.all ^ order.up[q])
        second = (order.down[t] << order.n) | (order.all ^ order.up[t])
        if (first ^ second).bit_count() != 2*value:
            continue
        orbit_count += 1
        # X = x iff x belongs to both its lower and upper comparison sets.
        for old in (q, t):
            model.add_implication(member[order.n+old], member[old])
    if (orbit_count != 1 or solver.solve(model) != cp_model.OPTIMAL
            or solver.best_objective_bound != value-1):
        raise ArithmeticError("could not exclude a further longitude maximizer")
    print("Maximum after excluding the two old values:", int(solver.best_objective_bound))
    return value


def main():
    order = Order()
    n = order.n
    down = order.down + [(m << n) | (order.all ^ order.up[i]) for i, m in enumerate(order.down)]
    up = [m | ((order.all ^ order.down[i]) << n) for i, m in enumerate(order.up)]
    up += [m << n for m in order.up]
    comparable = [a | b for a, b in zip(down, up)]
    covers = lower_covers(down)
    chains = chain_partition(down, covers)
    axes = set(transversals(chains, comparable))
    if not axes or any(a.bit_count() != len(chains) or
                       any((down[i] & a) != (1 << i) for i in bits(a)) for a in axes):
        raise ArithmeticError("invalid maximum antichain")
    print(f"Order dimension {len(chains)}, Boolean intervals of that dimension {len(axes)}", flush=True)
    families = {}
    for mask in axes:
        lower = list(bits(mask >> n))
        upper = list(bits(mask & order.all))
        separator = order.ids[union(order.coords[q] for q in lower)]
        common = order.all
        for q in upper:
            common &= order.down[q]
        if common != order.down[separator]:
            raise ArithmeticError("the global antichain has multiple separators")
        top = union(down[i] for i in bits(mask))
        families.setdefault(separator, []).append((top ^ mask, top))
    s, t = sorted(families, key=lambda i: order.coords[i].bit_count())
    if order.neg[s] != t or not (order.down[t] >> s) & 1:
        raise ArithmeticError("the two separators are not comparable negatives")
    distance = min((a & ~d).bit_count()+(c & ~b).bit_count()
                   for a, b in families[s] for c, d in families[t])
    print("Separator ranks", [order.coords[i].bit_count() for i in (s, t)],
          "size of their interval", (order.up[s] & order.down[t]).bit_count(),
          "family sizes", [len(families[i]) for i in (s, t)], "minimum distance", distance)
    print(f"Maximum longitude {maximum_longitude(order, down, covers)}")


if __name__ == "__main__":
    main()
