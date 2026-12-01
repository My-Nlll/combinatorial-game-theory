"""Check partition coverage, solve the fresh basis, and summarize resource use."""
import argparse
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

from evaluate import evaluate, read, write
from order import Order, bits
from run import BATCH, CUTOFF, compile_binaries, pack


def merge(folders, regenerate=True):
    first = folders[0]
    basis, easy = read(first/"basis.json.gz"), read(first/"easy.json.gz")
    counts = read(first/"catalogue.json")
    if len(counts)!=len(basis["measured"]):
        raise ValueError("wrong number of root catalogues")
    exact = [int(easy[m]) if m in easy else 0 for _,m,_ in basis["measured"]]
    seen = [bytearray(n) for n in counts]
    rows = 0
    reports = []
    phases = []
    sample = []
    auxrows={}
    auxreports=[]
    auxiliary=first.parent/"auxiliary"
    if (auxiliary/"deployment.json").exists():
        for node in read(auxiliary/"deployment.json")["nodes"]:
            if not node["released"]:raise ValueError("auxiliary release pending")
            if not node.get("cached"):continue
            r=node["root"]
            note=read(auxiliary/f"r{r}-receipt.json")
            if note["mask"]!=basis["measured"][r][1] or note["root_length"]!=counts[r]:
                raise ValueError("auxiliary root geometry")
            kept={}
            for k,group in read(auxiliary/f"r{r}.json.gz").items():
                for i,m,v,work in group:
                    if i in kept or i//BATCH!=int(k)//BATCH:raise ValueError("invalid auxiliary batch")
                    kept[i]=(m,v,work)
            expected={i for i in range(counts[r]) if (r+i//BATCH)%len(folders)==note["shard"]}
            if set(kept)!=expected or len(kept)!=note["received"]:raise ValueError("auxiliary coverage")
            auxrows[r]=kept
            auxreports.append(note)
    meta = {k:v for k,v in basis.items() if k!="planning_seconds"}
    for shard,folder in enumerate(folders):
        receipt = read(folder/"complete.json")
        if (receipt["shard"],receipt["shards"],receipt["batch"],receipt["cutoff"])!=(shard,len(folders),BATCH,CUTOFF):
            raise ValueError("shard identity or partition parameters")
        other = read(folder/"basis.json.gz")
        if {k:v for k,v in other.items() if k!="planning_seconds"}!=meta or read(folder/"easy.json.gz")!=easy or read(folder/"catalogue.json")!=counts:
            raise ValueError("shard input or presolve disagreement")
        got = 0
        for j in range(receipt["pages"]):
            for r,i,number,work in read(folder/f"page-{j:05d}.json.gz"):
                value=int(number)
                if not (0<=r<len(counts) and 0<=i<counts[r] and (r+i//BATCH)%len(folders)==shard
                        and not seen[r][i] and value>=1 and work>=0):
                    raise ValueError("invalid, duplicate, or misplaced result")
                seen[r][i]=1
                if r in auxrows and i in auxrows[r] and auxrows[r][i][1:]!=(number,work):
                    raise ArithmeticError("auxiliary and primary outputs disagree")
                exact[r]+=value
                rows+=work
                got+=1
        if got!=receipt["received"]:
            raise ValueError("page record total")
        reports.append(receipt)
        if (folder/"carry.json.gz").exists():
            from checkpoint import checkpoint
            carry=read(folder/"carry.json.gz")
            if checkpoint(folder,counts,carry)!=carry:
                raise ValueError("carried positions disagree with the numerical pages")
            previous=read(folder/"earlier-phases.json")
            if sum(phase["received"] for phase in previous)!=receipt["carried_values"]:
                raise ValueError("incorrect phase coverage")
            phases.extend(previous)
        phases.append(receipt)
    if any(0 in s for s in seen):
        raise ValueError("uncovered leaf")
    if regenerate:
        p=Order()
        with tempfile.TemporaryDirectory(prefix="day4-coverage-") as scratch:
            tmp=Path(scratch)
            planner,_=compile_binaries(tmp)
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
            from compute.restart_exact.verify_leaf_totals import build, exact_sample
            frontier=build("canonical_frontier",None,tmp)
            selected=set(sorted((r for r,n in enumerate(counts) if n>1),
                                key=lambda r:(-counts[r],r))[:24])
            for r,(_,h,_) in enumerate(basis["measured"]):
                m=int(h,16)
                if h in easy:
                    if counts[r]!=0:
                        raise ValueError("presolve ownership")
                else:
                    path=tmp/"root.in"
                    path.write_text(p.payload(m),encoding="ascii")
                    leaves=pack(planner,path,m.bit_count())
                    if len(leaves)!=counts[r]:
                        raise ValueError("fresh partition coverage")
                    if r in auxrows and any(leaves[i].decode()!=entry[0] for i,entry in auxrows[r].items()):
                        raise ArithmeticError("reconstructed auxiliary masks differ")
                    if r in selected:
                        # The low nibble comes first in the native packing.
                        ids=list(bits(m))
                        candidates=[(abs(mask.bit_count()-80),i,mask)
                                    for i,line in enumerate(leaves) if (mask:=int(line[::-1],16))]
                        for _,i,local in sorted(candidates)[:3]:
                            vertices=sum(1<<ids[j] for j in bits(local))
                            v,calls,peak=exact_sample(vertices,frontier,SimpleNamespace(
                                seconds=4,states=120000,max_calls=63),p.coords,p.down,p.up)
                            sample.append({"root":r,"leaf":i,"size":vertices.bit_count(),
                                           "count":None if v is None else str(v),"calls":calls,"peak_states":peak})
                            if v is not None: break
        expected={(x["root"],x["leaf"]):x["count"] for x in sample if x["count"] is not None}
        for folder,receipt in zip(folders,reports):
            for j in range(receipt["pages"]):
                for r,i,number,_ in read(folder/f"page-{j:05d}.json.gz"):
                    key=(r,i)
                    if key in expected and expected.pop(key)!=number:
                        raise ArithmeticError(f"independent frontier count differs at {r}/{i}")
        if expected:
            raise ValueError("missing sampled position")
    table = evaluate(basis,exact)
    return table, {"machines":phases,"auxiliary_machines":auxreports,"logical_shards":len(reports),"intervals":basis["candidate_intervals"],"free":len(basis["free"]),
                   "measurements":len(exact),"easy_inputs":len(easy),"outer_leaves":sum(counts),
                   "evaluated_bag_rows":rows,"frontier_sample":sample,
                   "worker_cpu_hours":sum(r["cpu_seconds"] for r in phases+auxreports)/3600}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",type=Path)
    cli.add_argument("shards",type=Path,nargs="+")
    args=cli.parse_args()
    table,report=merge(args.shards)
    args.output.mkdir(parents=True,exist_ok=True)
    write(args.output/"results.json.gz",table)
    write(args.output/"resources.json",report)
    print(table["g4"],table["a_G3"])
