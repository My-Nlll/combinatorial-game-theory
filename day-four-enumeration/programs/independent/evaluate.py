"""Replay an independent run from its interval witnesses and raw leaf counts."""
from collections import Counter
import gzip
import json
from pathlib import Path

from flint import fmpz_mat
from order import Order, bits
from traces import companion


def read(path):
    with gzip.open(path,"rt",encoding="utf8") if str(path).endswith(".gz") else open(path,encoding="utf8") as f:
        return json.load(f)


def write(path, obj):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp,"wt",encoding="utf8") if path.suffix==".gz" else tmp.open("w",encoding="utf8") as f:
        json.dump(obj,f,separators=(",",":"))
    tmp.replace(path)


def evaluate(plan, counts):
    p = Order()
    tau = companion(p)
    reps = sorted({min(i,v) for i,v in enumerate(tau)})
    col = {q:i for i,q in enumerate(reps)}
    n = len(reps)
    mat, rhs = fmpz_mat(n,n), fmpz_mat(n,1)
    row = 0
    def insert(left, right, constant):
        nonlocal row
        coeff = Counter()
        for sign,term in ((1,left),(-1,right)):
            if term is None:
                continue
            s,q,k = term
            if not (p.up[s] & (1 << q)) or k != p.core(s,q)[1]:
                raise ValueError("invalid trace interval or singleton shift")
            for j in bits(p.up[s]&p.down[q]):
                coeff[col[min(j,tau[j])]] += sign
            constant += sign*(k-int(s==0))
        for j,x in coeff.items():
            mat[row,j] = x
        rhs[row,0] = constant
        row += 1
    for left,right,image,reverse in plan["free"]:
        a = p.core(*left[:2])[0]
        b = p.core(*right[:2])[0]
        if image is None:
            if a != b:
                raise ValueError("literal core identity")
        else:
            vs = list(bits(a))
            if len(image)!=len(vs) or sorted(image)!=list(bits(b)):
                raise ValueError("core bijection")
            perm = dict(zip(vs,image))
            target = p.up if reverse else p.down
            for i,j in perm.items():
                if sum(1<<perm[k] for k in bits(p.down[i]&a)) != target[j]&b:
                    raise ValueError("core witness fails on the order")
        insert(left,right,0)
    if len(counts)!=len(plan["measured"]):
        raise ValueError("missing measurements")
    for (t,mask,_),v in zip(plan["measured"],counts):
        if int(mask,16)!=p.core(*t[:2])[0] or v<1:
            raise ValueError("measured core")
        insert(t,None,v)
    if row!=n:
        raise ValueError("wrong basis dimension")
    sol = mat.solve(rhs)
    if any(sol[i,0].q!=1 or sol[i,0]<=0 for i in range(n)) or mat*sol!=rhs:
        raise ValueError("integer reconstruction")
    masses = [int(sol[col[min(j,tau[j])],0]) for j in range(p.n)]
    down = [1+sum(masses[j] for j in bits(m)) for m in p.down]
    A = 1+sum(masses)
    g = A+sum(x*down[p.neg[j]] for j,x in enumerate(masses))
    if down[-1]!=A:
        raise ArithmeticError("bottom-to-top reconstruction")
    return {"g4":str(g),"a_G3":str(A),"coordinates":p.coords,
            "join_masses":list(map(str,masses)),"D":list(map(str,down))}
