"""Post-run comparison only. The independent solver never imports this module."""
from pathlib import Path
import sys
from zipfile import ZipFile
import igraph

from evaluate import read
from order import Order, bits


def correspondence():
    root=Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root/"programs"))
    from compute.restart_exact.export_ideal_bag_input import load_geometry
    from compute.common import INTERFACE
    p=Order()
    down,_,coords,gens=load_geometry()
    def graph(rows):
        return igraph.Graph(n=44,edges=[(i,j) for j,r in enumerate(rows) for i in bits(r^(1<<j))],directed=True)
    source=graph(p.lower)
    dest=graph([coords[v] for v in gens])
    success,mapping,_=source.isomorphic_vf2(dest,return_mapping_12=True)
    if not success:
        raise ValueError("historical order has no generator correspondence")
    ids={m:i for i,m in enumerate(coords)}
    perm=[ids[sum(1<<mapping[b] for b in bits(m))] for m in p.coords]
    if len(set(perm))!=p.n or any(sum(1<<perm[j] for j in bits(p.down[i]))!=down[k] for i,k in enumerate(perm)):
        raise ValueError("order correspondence")
    negate=read(INTERFACE/"structure.json")["symmetry"]["negation"]
    if any(perm[p.neg[i]]!=negate[k] for i,k in enumerate(perm)):
        raise ValueError("game negation correspondence")
    target=read(root/"evidence/restart-exact-target-20261130.json")
    fields=target["inputs"]
    with ZipFile(root/fields["portable_legacy_inputs"]) as z:
        lines=z.read(fields["legacy_files"][0]).decode("utf-8-sig").splitlines()
    bit_map=target["coordinates"]["legacy_Q44_bit_to_current_bit"]
    old_ids=[ids[sum(1<<bit_map[b] for b in bits(int(l.split()[2],16)))] for l in lines if l.startswith("G ")]
    old_trace={old_ids[int(l.split()[2])] for l in lines if l.startswith("O ")}
    if {perm[i] for i in p.generators[:22]}!=old_trace:
        raise ValueError("day-two trace correspondence")
    return p,perm,mapping


def compare(path):
    p,perm,mapping=correspondence()
    root=Path(__file__).resolve().parents[2]
    old=read(root/"evidence/full-s818/exact-results.json")
    new=read(path)
    if new["coordinates"]!=p.coords:
        raise ValueError("independent coordinate order")
    for col in ("D","join_masses"):
        if new[col]!=[old[col][k] for k in perm]:
            raise ArithmeticError(f"historical {col} differs")
    if any(new[key]!=old[key] for key in ("g4","a_G3")):
        raise ArithmeticError("historical totals differ")
    return {"global_integers":2,"matched_vertices":p.n,"pointwise_columns":["D","join_masses"],
            "matched_negations":p.n,"matched_trace_generators":22,"generator_permutation":mapping}


if __name__=="__main__":
    print(compare(Path(sys.argv[1])))
