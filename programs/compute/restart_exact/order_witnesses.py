"""Construct or check explicit order (anti-)isomorphisms used by the enumeration."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import cache
import gzip
import json
from zipfile import ZipFile

from compute.bounds.restart_model import TARGET
from compute.common import INFO, INTERFACE, ROOT, STORAGE, iter_bits, read_json, read_order
from compute.join_histogram.common import ORDER, load_ideal_masks
from compute.restart_exact.collect_shards import OUT


def unite(masks):
    result = 0
    for m in masks:
        result |= m
    return result


def transpose(rows):
    cols = [0]*len(rows)
    for x, row in enumerate(rows):
        for y in iter_bits(row):
            cols[y] |= 1 << x
    return cols


def game_order():
    doc = read_json(STORAGE/"inputs/games-day3.json")
    games = doc["games"]
    n = len(games)
    for x, g in enumerate(games):
        options = g["left"]+g["right"]
        if any(not 0 <= v < x for v in options) or g["birthday"] != 1+max(
                (games[v]["birthday"] for v in options), default=-1):
            raise ValueError("ill-founded option table or incorrect birthday")
    @cache
    def le(x, y):
        return (all(not le(y, l) for l in games[x]["left"])
                and all(not le(r, x) for r in games[y]["right"]))
    opts = sorted({i for g in games for i in g["left"]+g["right"]})
    below = {i:sum(1<<y for y in range(n) if le(y,i)) for i in opts}
    right_parents = {i:sum(1<<y for y,g in enumerate(games) if i in g["right"]) for i in opts}
    up = [((1<<n)-1) & ~unite(below[l] for l in g["left"])
          & ~unite(right_parents[r] for r in opts if le(r,x)) for x,g in enumerate(games)]
    if up != [int.from_bytes(bytes.fromhex(v),"little") for v in doc["order_rows_hex_little"]]:
        raise ValueError("option recursion disagrees with stored comparison table")
    down = transpose(up)
    for x in range(n):
        if up[x]&down[x] != 1<<x:
            raise ValueError("duplicate game value")
        left=games[x]["left"]
        right=games[x]["right"]
        for opts, order in ((left,up),(right,down)):
            mask=sum(1<<i for i in set(opts))
            if len(opts)!=mask.bit_count() or any((order[i]&mask)!=(1<<i) for i in opts):
                raise ValueError("repeated or dominated option")
        if any(down[x]>>r&1 for l in left for r in games[l]["right"]) or any(
                up[x]>>l&1 for r in right for l in games[r]["left"]):
            raise ValueError("reversible option")
    # Starting from day zero, the weak-pair formula gives the next cardinality
    # by enumerating the small previous day's antichains.
    for day in range(3):
        day_set = sum(1<<i for i,g in enumerate(games) if g["birthday"] <= day)
        def antichains(rest, chosen):
            yield chosen
            while rest:
                bit = rest & -rest
                rest ^= bit
                x = bit.bit_length()-1
                yield from antichains(rest & ~(up[x]|down[x]), chosen|bit)
        small = list(antichains(day_set, 0))
        total = 0
        for a in small:
            possible = day_set
            for v in iter_bits(a):
                possible &= up[v]
            total += sum(not b & ~possible for b in small)
        if total != sum(g["birthday"] <= day+1 for g in games):
            raise ValueError("day census mismatch")
    return down, up


def verify_map(mapping, s, t, da, db):
    if set(mapping) != set(iter_bits(s)) or set(mapping.values()) != set(iter_bits(t)) or len(mapping) != t.bit_count():
        return False
    return all(sum(1<<mapping[j] for j in iter_bits(da[i]&s)) == db[k]&t for i,k in mapping.items())


def iso(s, t, da, ua, db, ub):
    # Refinement only finds candidates. Acceptance uses the entire order matrix.
    if s.bit_count() != t.bit_count():
        return None
    sides = [list(iter_bits(s)),list(iter_bits(t))]
    def covers(vertices, subset, down):
        high = sorted(vertices, key=lambda v:down[v].bit_count(), reverse=True)
        edges = {}
        for v in vertices:
            remaining = (down[v]&subset) ^ (1<<v)
            lower = []
            for p in high:
                if not remaining:
                    break
                if remaining>>p&1:
                    lower.append(p)
                    remaining &= ~down[p]
            edges[v] = lower
        return edges
    neighborhoods = [(covers(v,m,d),covers(v,m,u)) for v,m,d,u in zip(sides,(s,t),(da,db),(ua,ub))]
    colors = [{i:((m&d[i]).bit_count(), (m&u[i]).bit_count()) for i in v}
              for v,m,d,u in zip(sides,(s,t),(da,db),(ua,ub))]
    def refine(colors):
        for _ in range(len(sides[0])+1):
            if Counter(colors[0].values()) != Counter(colors[1].values()):
                return None
            palette = {}
            new = []
            for c,(succ,pred) in zip(colors,neighborhoods):
                current = {}
                for i in c:
                    sig = (c[i],tuple(sorted(c[j] for j in succ[i])),tuple(sorted(c[j] for j in pred[i])))
                    current[i] = palette.setdefault(sig,len(palette))
                new.append(current)
            if len(palette) == len(set(colors[0].values())):
                colors = new
                break
            colors = new
        groups = [defaultdict(list), defaultdict(list)]
        for g,c in zip(groups,colors):
            for i,k in c.items():
                g[k].append(i)
        if {k:len(v) for k,v in groups[0].items()} != {k:len(v) for k,v in groups[1].items()}:
            return None
        guess = {i:j for k,left in groups[0].items() for i,j in zip(left,groups[1][k])}
        if verify_map(guess,s,t,da,db):
            return guess
        choices = [k for k,v in groups[0].items() if len(v)>1]
        if not choices:
            return None
        key = min(choices,key=lambda k:len(groups[0][k]))
        v = groups[0][key][0]
        mark = len(groups[0])
        for w in groups[1][key]:
            a,b = [c.copy() for c in colors]
            a[v]=b[w]=mark
            found = refine([a,b])
            if found is not None:
                return found
        return None
    return refine(colors)


def claims(down,up,coords,generators):
    target = read_json(TARGET)
    fields = target["inputs"]
    names = fields["legacy_files"]
    with ZipFile(ROOT/fields["portable_legacy_inputs"]) as z:
        lines, cores, classes, counts = [z.read(names[i]).decode("utf-8-sig").splitlines() for i in range(4)]
    perm = target["coordinates"]["legacy_Q44_bit_to_current_bit"]
    owner = {m:i for i,m in enumerate(coords)}
    ids = [owner[sum(1<<perm[b] for b in iter_bits(int(r.split()[2],16)))] for r in lines if r.startswith("G ")]
    old = sum(1<<ids[int(r.split()[2])] for r in lines if r.startswith("O "))
    if len(ids)!=len(down) or len(set(ids))!=len(ids) or old.bit_count()!=22 or old & ~generators:
        raise ValueError("invalid trace coordinates")
    cls = {int(r["core_id"]):int(r["iso_or_anti_class"]) for r in csv.DictReader(classes,delimiter="\t")}
    table = {}
    for line in cores:
        r=json.loads(line)
        m=sum(1<<ids[b] for b in iter_bits(int(r["state_hex"],16)))
        table[m]=cls[r["core_id"]]
    first = {}
    scopes = []
    for v in ids:
        f=down[v]&~unite(down[e] for e in iter_bits(old&down[v]))
        scopes.append(f)
        first.setdefault(table[f],f)
    status=read_json(INFO/"section_status.json")["rows"]
    dclass={}
    for v in ids:
        dclass.setdefault(status[v]["d"]["class_id"],v)
    def scope(kind,ref):
        if kind=="f":
            return first[ref]
        v=dclass[ref]
        if kind=="d":
            return down[v]
        if kind!="n":
            raise ValueError(kind)
        return down[v]&~unite(down[e] for e in iter_bits(down[v]&generators))
    def trim(m,k):
        singles=sum(1<<i for i in iter_bits(m) if not m&~(down[i]|up[i]))
        if singles.bit_count()!=k:
            raise ValueError("wrong singleton shift")
        return m^singles
    known={int(r["class"]):int(r["ideal_count"]) for r in csv.DictReader(counts,delimiter="\t")}
    known.update({int(k):int(v) for k,v in fields["supplement_to_legacy_Q07_exact_F_counts"].items()})
    pairs, constants = {}, {}
    for i,(kind,*data) in enumerate(target["basis_sources"]):
        if kind=="archived_f":
            t,c=data
            if table[scopes[t]]!=c:
                raise ValueError("wrong trace class")
            constants[i]=(scopes[t],known[c])
        elif kind=="same_f":
            t,l,c=data
            if table[scopes[t]]!=c or table[scopes[l]]!=c:
                raise ValueError("wrong equal trace class")
            pairs[i]=(scopes[t],scopes[l])
        elif kind=="trimmed_isomorphism":
            a,x,j,b,y,k=data
            pairs[i]=(trim(scope(a,x),j),trim(scope(b,y),k))
        else:
            raise ValueError(kind)
    return pairs, constants


WITNESSES = OUT/"order-witnesses.json.gz"


def audit(construct=False):
    gd,gu=game_order()
    down,up=read_order(ORDER)
    coords=load_ideal_masks()
    universe=(1<<len(down))-1
    def generators(rows):
        principal=set(rows)
        return sum(1<<v for v,r in enumerate(rows) if (r^(1<<v)) in principal)
    g=generators(gd)
    h=generators(down)
    if g.bit_count()!=44 or h.bit_count()!=44:
        raise ValueError("join-irreducible census")
    if construct:
        m=iso(g,h,gd,gu,down,up)
        if m is None:
            raise ValueError("no lattice correspondence")
        rec={"generators":[m[i] for i in iter_bits(g)],"rows":{}}
    else:
        rec=json.loads(gzip.decompress(WITNESSES.read_bytes()))
        m=dict(zip(iter_bits(g),rec["generators"],strict=True))
    if not verify_map(m,g,h,gd,down):
        raise ValueError("invalid generator correspondence")
    lookup={d&h:i for i,d in enumerate(down)}
    mapped={i:lookup[sum(1<<m[k] for k in iter_bits(d&g))] for i,d in enumerate(gd)}
    if not verify_map(mapped,universe,universe,gd,down):
        raise ValueError("canonical game order differs from production order")
    coord_rows=[sum(1<<j for j,b in enumerate(coords) if b&~a==0) for a in coords]
    if coord_rows!=down:
        raise ValueError("ideal coordinates disagree with the order")
    sym=read_json(INTERFACE/"structure.json")["symmetry"]
    for name,order in (("companion",down),("negation",up)):
        f=sym[name]
        if any(f[f[i]]!=i for i in range(len(down))) or not verify_map(dict(enumerate(f)),universe,universe,down,order):
            raise ValueError("invalid symmetry "+name)
    pairs,constants=claims(down,up,coords,h)
    for i,(s,t) in pairs.items():
        if construct:
            match=None
            for anti,db,ub in ((False,down,up),(True,up,down)):
                match=iso(s,t,down,up,db,ub)
                if match is not None:
                    break
            if match is None:
                raise ValueError(f"no witness for equation {i}")
            rec["rows"][str(i)]=[anti,[match[v] for v in iter_bits(s)]]
        anti,images=rec["rows"][str(i)]
        if not verify_map(dict(zip(iter_bits(s),images,strict=True)),s,t,down,up if anti else down):
            raise ValueError(f"invalid witness for equation {i}")
    if set(rec["rows"])!={str(i) for i in pairs} or (len(pairs),len(constants))!=(66,16):
        raise ValueError("incomplete basis coverage")
    if construct:
        WITNESSES.write_bytes(gzip.compress(json.dumps(rec,separators=(",",":")).encode(),mtime=0))
    print("PASS canonical option comparisons, days 0--3, 44 generators, 1474 vertices, two involutions, 66 order witnesses.")
    return constants


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--construct",action="store_true")
    audit(p.parse_args().construct)
