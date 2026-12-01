"""Test the trace-selection decisions over the rationals using an exact FLINT inverse."""
import argparse
from functools import cache
from pathlib import Path
from flint import fmpz_mat
from evaluate import write
from order import Order,bits
from traces import companion,easy_masks,plan


def study(basis,candidates):
    p=Order()
    tau=companion(p)
    reps=sorted({min(i,j) for i,j in enumerate(tau)})
    n=len(reps)
    columns={r:i for i,r in enumerate(reps)}
    col=[columns[min(i,j)] for i,j in enumerate(tau)]
    def raw(s,q):
        row=[0]*n
        for v in bits(p.up[s]&p.down[q]):
            row[col[v]]+=1
        return row
    rows=[]
    for left,right,_,_ in basis["free"]:
        rows.append([a-b for a,b in zip(raw(*left[:2]),raw(*right[:2]))])
    rows.extend(raw(*t[:2]) for t,_,_ in basis["measured"])
    mat=fmpz_mat(rows)
    num,den=mat.inv().numer_denom()
    identity=mat*num
    if any(identity[i,j]!=(den if i==j else 0) for i in range(n) for j in range(n)):
        raise ArithmeticError("basis inverse")
    entries=[int(x) for x in num.entries()]
    # An interval difference has absolute coefficient at most 2|P|max|num_ij|
    # in these scaled basis coordinates. The larger radix keeps signed digits
    # unique and lets the highest nonzero coordinate be read from the magnitude.
    width=max(2,(8*p.n*max(map(abs,entries))).bit_length())
    vectors=[sum(x<<(width*j) for j,x in enumerate(entries[i*n:(i+1)*n]) if x) for i in range(n)]
    blocks=[]
    for start in range(0,p.n,8):
        table=[0]
        for c in col[start:start+8]:
            table+= [v+vectors[c] for v in table]
        blocks.append(table)
    @cache
    def interval(s,q):
        mask=p.up[s]&p.down[q]
        data=mask.to_bytes((mask.bit_length()+7)//8,"little")
        return sum(blocks[i][b] for i,b in enumerate(data) if b)
    def highest(value):
        return ((2*abs(value)).bit_length()-1)//width if value else -1
    free=len(basis["free"])
    acquisitions=[]
    for s,q,t,u in candidates["equalities"]:
        j=highest(interval(s,q)-interval(t,u))
        if j>=free:
            acquisitions.append([s,q,t,u,j])
    selected=[(t[0],t[1],m) for t,m,_ in basis["measured"]]
    index=0
    extra=[]
    for s,q,m in candidates["measurements"]:
        v=interval(s,q)
        if index<len(selected) and selected[index]==(s,q,m):
            if v!=int(den)<<(width*(free+index)):
                raise ArithmeticError("basis coordinate of selected measurement")
            index+=1
        elif highest(v)>=free+index:
            extra.append([s,q,highest(v)])
    if index!=len(selected):
        raise ValueError("candidate list does not reproduce the measured basis")
    return {"intervals":basis["candidate_intervals"],"basis_dimension":n,"inverse_denominator":int(den),
            "free_selected":free,"free_tested":len(candidates["equalities"]),
            "measurements_tested":len(candidates["measurements"]),
            "free_outside_binary_span":acquisitions,"measurements_outside_binary_prefix":extra}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode",choices=("fixed","multi"))
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    candidates={"equalities":[],"measurements":[]}
    basis=plan(args.mode,easy_masks(Order()),candidates)
    write(args.output,study(basis,candidates))
