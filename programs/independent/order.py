"""Construct G3 from Fraser--Hirshberg--Wolfe, Theorem 4, and Conway comparison.

The sole data input is Clow, Davies and McKay's ancillary games.txt,
arXiv:2505.06206v1. The first 22 coordinates are the old games and the next
22 are the forms {g | -2}. The generated IDs follow a linear extension.
"""
from functools import cache
from itertools import combinations
from pathlib import Path
import re

FORMS = Path(__file__).resolve().parents[2] / "evidence/independent/input/games.txt"


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def union(parts):
    value = 0
    for part in parts:
        value |= part
    return value


@cache
def le(x, y):
    return (not any(le(y, left) for left in x[0])
            and not any(le(right, x) for right in y[1]))


@cache
def negate(x):
    return tuple(negate(g) for g in x[1]), tuple(negate(g) for g in x[0])


def next_small_day(previous):
    antichains = [a for k in range(len(previous) + 1) for a in combinations(previous, k)
                  if all(not le(x, y) and not le(y, x) for x, y in combinations(a, 2))]
    values = list(previous)
    for left in antichains:
        for right in antichains:
            g = left, right
            if not any(le(g, h) and le(h, g) for h in values):
                values.append(g)
    return values


@cache
def atomic(token):
    zero = (), ()
    if token.startswith("*"):
        n = int(token[1:] or 1)
        options = (zero,) + tuple(atomic("*"+str(k)) for k in range(1,n))
        return options, options
    n = int(token)
    if not n:
        return zero
    return ((atomic(str(n-1)),),()) if n>0 else ((),(atomic(str(n+1)),))


def parse(line):
    tokens = re.findall(r"\*\d*|-?\d+|[{},|]",line)
    if "".join(tokens)!=line:
        raise ValueError("unknown published form token")
    pos = 0
    def game():
        nonlocal pos
        token = tokens[pos]
        pos += 1
        if token != "{":
            return atomic(token)
        sides = []
        for delimiter in ("|","}"):
            options = []
            if tokens[pos]!=delimiter:
                while True:
                    options.append(game())
                    if tokens[pos]!=",":
                        break
                    pos += 1
            if tokens[pos]!=delimiter:
                raise ValueError("invalid published option set")
            pos += 1
            sides.append(tuple(options))
        return tuple(sides)
    result = game()
    if pos!=len(tokens):
        raise ValueError("trailing published tokens")
    return result


@cache
def external_forms():
    return tuple(parse(line) for line in FORMS.read_text(encoding="ascii").splitlines())


class Order:
    def __init__(self):
        zero = (), ()
        old = next_small_day(next_small_day([zero]))
        minus_two = (), (((), (zero,)),)
        generators = old + [((g,), (minus_two,)) for g in old]
        if len(old) != 22:
            raise ValueError("day-two census")
        lower = [sum(1 << i for i, x in enumerate(generators) if le(x, y))
                 for y in generators]
        ideals = [0]
        for i in sorted(range(44), key=lambda i: lower[i].bit_count()):
            predecessors = lower[i] ^ (1 << i)
            ideals.extend([m | (1 << i) for m in ideals if not predecessors & ~m])
        published = external_forms()
        labels = [sum(1<<i for i,j in enumerate(generators) if le(j,g)) for g in published]
        self.coords = sorted(labels, key=lambda m: (m.bit_count(), m))
        self.n = len(self.coords)
        if self.n != 1474 or len(set(labels)) != self.n or set(ideals)!=set(labels):
            raise ValueError("day-three census")
        ids = {m: i for i, m in enumerate(self.coords)}
        self.generators = [ids[m] for m in lower]
        # The 44 coordinate bit columns encode the principal filters of the generators.
        cols = [sum(1 << i for i,m in enumerate(self.coords) if m >> b & 1) for b in range(44)]
        self.all = (1 << self.n) - 1
        full = (1 << 44) - 1
        self.down = [self.all ^ union(cols[b] for b in bits(full ^ m)) for m in self.coords]
        self.up = [self.all ^ union(self.all ^ cols[b] for b in bits(m)) for m in self.coords]
        dual = [sum(1 << i for i,x in enumerate(generators) if le(x, negate(y))) for y in generators]
        self.neg = [ids[full ^ union(full ^ dual[b] for b in bits(m))] for m in self.coords]
        if any(self.neg[j] != i for i,j in enumerate(self.neg)):
            raise ValueError("game negation is not involutory")
        self.forced = [union(self.down[self.generators[b]] for b in bits(m)) for m in self.coords]
        self.lower = lower
        self.ids = ids
        self.comp = [d | u for d,u in zip(self.down,self.up)]
        self.published_ids = [ids[m] for m in labels]
        byid = [g for _,g in sorted(zip(labels,published),key=lambda pair:ids[pair[0]])]
        opts = {v for g in byid for side in g for v in side}
        # Conway comparison in the input labelling, batched over recurring
        # options. Check every entry against coordinate inclusion.
        below = {v:sum(1<<i for i,g in enumerate(byid) if le(g,v)) for v in opts}
        parents = {r:sum(1<<i for i,g in enumerate(byid) if r in g[1]) for r in opts}
        for i,g in enumerate(byid):
            blocked = union(below[v] for v in g[0]) | union(parents[v] for v in opts if le(v,g))
            if self.up[i] != self.all ^ blocked or not le(negate(g),byid[self.neg[i]]) or not le(byid[self.neg[i]],negate(g)):
                raise ValueError("external Conway comparisons or negations disagree")

    def trace(self, q, selection):
        return self.ids[union(self.lower[b] for b in bits(self.coords[q] & selection))]

    def core(self, s, q):
        residual = self.down[q] & ~self.forced[s]
        singles = sum(1 << v for v in bits(residual) if not residual & ~self.comp[v])
        return residual ^ singles, singles.bit_count()

    def cover_edges(self, vertices):
        vs = list(bits(vertices))
        numbers = {v:i for i,v in enumerate(vs)}
        edges = []
        for i,v in enumerate(vs):
            rest = vertices & self.down[v] ^ (1 << v)
            while rest:
                u = rest.bit_length() - 1
                edges.append((numbers[u],i))
                rest &= ~self.down[u]
        return vs, edges

    def payload(self, vertices):
        return "0 %d 0 0\n" % vertices.bit_count() + "".join(
            f"{self.coords[i]}\n" for i in bits(vertices))
