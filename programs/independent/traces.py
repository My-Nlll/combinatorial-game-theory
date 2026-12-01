"""Select exact trace equations from the input order, without numerical counts."""
from collections import Counter, defaultdict
from functools import lru_cache
from time import perf_counter

import igraph
from order import Order, bits, union
from native import Native


def companion(p):
    edges = [(i,j) for j,m in enumerate(p.lower) for i in bits(m ^ (1 << j))]
    autos = igraph.Graph(n=44, edges=edges, directed=True).automorphism_group()
    if len(autos) != 1:
        raise ValueError("expected one nonidentity generator")
    perm = autos[0]
    if {tuple((perm[i],perm[j])) for i,j in edges} != set(edges):
        raise ValueError("generator permutation")
    return [p.ids[sum(1 << perm[b] for b in bits(m))] for m in p.coords]


def canonical(p, mask):
    """Exact directed cover graph in its canonical labelling, up to reversal."""
    vs, edges = p.cover_edges(mask)
    g = igraph.Graph(n=len(vs), edges=edges, directed=True)
    def code(graph):
        perm = graph.canonical_permutation()
        canon = graph.permute_vertices(perm)
        return tuple(sorted(canon.get_edgelist())), [vs[k] for k in perm]
    key, mapping = code(g)
    g.reverse_edges()
    dual, dual_map = code(g)
    if dual < key:
        return dual, dual_map, True
    return key, mapping, False


def matches(p, first, second):
    a, am, ad = canonical(p, first)
    b, bm, bd = canonical(p, second)
    if a != b or len(am) != len(bm):
        raise ArithmeticError("cover graph identification")
    mapping = dict(zip(am,bm))
    dest = p.up if ad != bd else p.down
    for i,j in mapping.items():
        if sum(1 << mapping[k] for k in bits(p.down[i] & first)) != dest[j] & second:
            raise ArithmeticError("restricted order matrix identification")
    return [mapping[k] for k in bits(first)], ad != bd


class BinaryBasis:
    """A nonsingular minor modulo two is also nonsingular over the rationals."""
    def __init__(self):
        self.rows = {}

    def insert(self, row):
        while row:
            pivot = row.bit_length() - 1
            if pivot not in self.rows:
                self.rows[pivot] = row
                return True
            row ^= self.rows[pivot]
        return False


def easy_masks(p):
    return sorted({m for q in range(p.n) if (m:=p.core(q,q)[0]).bit_count() <= 96})


def plan(mode, easy=(), candidates=None):
    started = perf_counter()
    p = Order()
    tau = companion(p)
    reps = sorted({min(i,j) for i,j in enumerate(tau)})
    old = (1 << 22) - 1
    full = (1 << 44) - 1
    kernels = {q:p.core(q,q)[0] for q in reps}
    # The pilot score represents bag work by the sizes and widths of rank levels.
    @lru_cache(maxsize=None)
    def difficulty(mask):
        ranks = Counter(p.coords[i].bit_count() for i in bits(mask))
        width = max(ranks.values(),default=0)
        return (width, sum(n*n for n in ranks.values()), mask.bit_count())
    hardest = set(sorted(reps,key=lambda q:difficulty(kernels[q]),reverse=True)[:96])
    pairs = set()
    for q in reps:
        pairs.update([(0,q),(q,q),(p.trace(q,old),q)])
        if mode == "multi":
            selections = [full ^ old, old & 0x55555555555, full & 0x55555555555,
                          old | ((full ^ old) & 0x55555555555)]
            if q in hardest:
                # Vary one forced generator on either side of the historical trace.
                selections += [old ^ (1 << b) for b in bits(p.coords[q])]
                # All lower covers and intervals ending at an immediate successor.
                for b in bits(p.coords[q]):
                    m = p.coords[q] ^ (1 << b)
                    if m in p.ids:
                        pairs.add((p.ids[m],q))
                for b in bits(full ^ p.coords[q]):
                    m = p.coords[q] | (1 << b)
                    if m in p.ids:
                        pairs.add((q,p.ids[m]))
                # All possible traces at each expensive top. Also slide a
                # four-rank window above it so expensive interior coefficients
                # can cancel between two different tops.
                pairs.update((s,q) for s in bits(p.down[q]))
                near_low = [s for s in bits(p.down[q]) if (p.coords[q]^p.coords[s]).bit_count() <= 2]
                near_high = [t for t in bits(p.up[q]) if (p.coords[t]^p.coords[q]).bit_count() <= 2]
                pairs.update((s,t) for s in near_low for t in near_high)
            pairs.update((p.trace(q,o),q) for o in selections)
    # Use complementary points too: negation gives an anti-isomorphism, but
    # interval equations are formed with the original joins in each orientation.
    # The two chosen 22-point families are closed under the companion when intact.
    bymask = defaultdict(list)
    native = Native(p)
    p.cover_edges = native.cover_edges
    coarse = defaultdict(list)
    for s,q,mask,k,signature in native.profiles(sorted(pairs)):
        if mask not in bymask:
            coarse[signature].append(mask)
        bymask[mask].append((s,q,k))
    groups = []
    for bucket in coarse.values():
        if len(bucket) == 1:
            groups.append(bucket)
        else:
            refined = defaultdict(list)
            for mask in bucket:
                refined[canonical(p,mask)[0]].append(mask)
            groups.extend(refined.values())
    # Combine interval indicators in the companion-orbit basis, keeping parity.
    @lru_cache(maxsize=None)
    def row(s,q):
        result = 0
        for i in bits(p.up[s]&p.down[q]):
            result ^= 1 << min(i,tau[i])
        return result
    basis = BinaryBasis()
    free, options = [], []
    easy = set(easy)
    for group in groups:
        base = min(group, key=lambda m:(m not in easy,difficulty(m),m))
        left = min(bymask[base],key=lambda t:((p.up[t[0]]&p.down[t[1]]).bit_count(),t))
        for mask in group:
            for right in bymask[mask]:
                if candidates is not None and left[:2]!=right[:2]:
                    candidates["equalities"].append([*left[:2],*right[:2]])
                if basis.insert(row(*left[:2]) ^ row(*right[:2])):
                    mapping, reverse = matches(p,base,mask) if base != mask else (None,False)
                    free.append([left,right,mapping,reverse])
        if base.bit_count() <= 1024:
            options.append((base not in easy,difficulty(base),left,base))
    measured = []
    for _,score,t,mask in sorted(options):
        if candidates is not None:
            candidates["measurements"].append([*t[:2],hex(mask)])
        if basis.insert(row(*t[:2])):
            measured.append([t,hex(mask),score])
    if len(basis.rows) != len(reps):
        raise ArithmeticError("incomplete independent basis")
    return {"mode":mode,"candidate_intervals":len(pairs),"literal_cores":len(bymask),
            "iso_classes":len(groups),"orbit_count":len(reps),"free":free,
            "measured":measured,"planning_seconds":perf_counter()-started}


if __name__ == "__main__":
    import argparse, gzip, json
    cli = argparse.ArgumentParser()
    cli.add_argument("mode", choices=("fixed","multi"))
    cli.add_argument("output")
    args = cli.parse_args()
    result = plan(args.mode,easy_masks(Order()))
    with gzip.open(args.output,"wt",encoding="utf8") as out:
        json.dump(result,out,separators=(",",":"))
    print({k:len(v) if isinstance(v,list) else v for k,v in result.items()})
