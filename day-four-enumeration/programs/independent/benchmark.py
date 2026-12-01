"""Compare the two trace designs by their exact scheduled inputs after presolve."""
import argparse
import subprocess
import tempfile
import time
from pathlib import Path
from collections import Counter
from evaluate import read, write
from order import Order, bits
from run import CUTOFF, NO_WINDOW, compile_binaries, easy_counts, pack
from traces import companion


def targeted_workload(fixed, catalogue):
    """Compare the search targets with actual outer partition sizes."""
    p=Order()
    reps=sorted({min(i,j) for i,j in enumerate(companion(p))})
    def score(q):
        mask=p.core(q,q)[0]
        ranks=Counter(p.coords[i].bit_count() for i in bits(mask))
        return max(ranks.values(),default=0),sum(n*n for n in ranks.values()),mask.bit_count()
    targets=set(sorted(reps,key=score,reverse=True)[:96])
    rows=read(fixed)["measured"]
    counts=read(catalogue)
    if len(rows)!=len(counts): raise ValueError("catalogue and basis disagree")
    ordered=sorted(range(len(rows)),key=lambda i:-counts[i])
    heavy=ordered[:36]
    hit=[i for i in heavy if rows[i][0][1] in targets]
    return {"targeted_tops":len(targets),"largest_roots":len(heavy),"target_hits":len(hit),
            "leaves_at_hits":sum(counts[i] for i in hit),"total_leaves":sum(counts)}


def benchmark(fixed, multi):
    plans=[read(path) for path in (fixed,multi)]
    p=Order()
    with tempfile.TemporaryDirectory(prefix="day4-ab-") as temp:
        tmp=Path(temp)
        planner,worker=compile_binaries(tmp)
        easy=easy_counts(p,worker)
        sets=[{x[1] for x in item["measured"]} for item in plans]
        scheduled=[s-easy.keys() for s in sets]
        same=scheduled[0]&scheduled[1]
        different=[s-scheduled[1-i] for i,s in enumerate(scheduled)]
        # A substantial-gain decision needs information about the changed work.
        # Record any unresolved large differences explicitly.
        changes=[]
        for d in different:
            manageable=[h for h in sorted(d) if int(h,16).bit_count()<=CUTOFF]
            payload="".join(f"{i} {p.payload(int(h,16))}" for i,h in enumerate(manageable))
            start=time.perf_counter()
            result=subprocess.check_output([str(worker),"--stream"],input=payload,text=True,creationflags=NO_WINDOW)
            changes.append({"total":len(d),"whole_counts":len(result.splitlines()),
                            "bag_rows":sum(int(l.split()[2]) for l in result.splitlines()),
                            "seconds":time.perf_counter()-start,"sizes":sorted(int(h,16).bit_count() for h in d)})
        h=next(x[1] for x in reversed(plans[0]["measured"]) if x[1] in same)
        root=tmp/"hard.in"
        root.write_text(p.payload(int(h,16)),encoding="ascii")
        leaves=pack(planner,root,int(h,16).bit_count())
        # Compare the general 1024-bit and specialized 320-bit executables on
        # identical leaf geometry and check counts and visited DP rows together.
        ids=[(i*len(leaves))//8 for i in range(8)]
        payload=b"".join(str(i).encode()+b" "+leaves[i]+b"\n" for i in ids)
        timings=[[],[]]
        outputs=[]
        for j in (0,1,1,0):
            start=time.perf_counter()
            out=subprocess.check_output([str((planner,worker)[j]),str(root),"batch-leaves"],input=payload,creationflags=NO_WINDOW)
            timings[j].append(time.perf_counter()-start)
            outputs.append(out)
        if len(set(outputs))!=1:
            raise ArithmeticError("word specialization changed a count or row count")
        return {"plans":[{k:v for k,v in item.items() if k not in ("free","measured")}
                          | {"free":len(item["free"]),"measured":len(item["measured"])} for item in plans],
                "easy_masks":len(easy),"post_presolve_roots":list(map(len,scheduled)),
                "common_post_presolve_roots":len(same),"changed_post_presolve":changes,
                "different_measured_before_presolve":[sorted(int(k,16).bit_count() for k in s-sets[1-i]) for i,s in enumerate(sets)],
                "common_hard_root_interval":next(x[0][:2] for x in plans[0]["measured"] if x[1]==h),
                "common_hard_outer_leaves":len(leaves),"sample_leaf_indices":ids,
                "sample_counts_and_rows":[line.split() for line in outputs[0].decode().splitlines()],
                "seconds_general_then_specialized":timings}


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("fixed",type=Path)
    cli.add_argument("multi",type=Path)
    cli.add_argument("out",type=Path)
    cli.add_argument("--catalogue",type=Path,help="outer leaf catalogue in fixed-basis order")
    args=cli.parse_args()
    report=benchmark(args.fixed,args.multi)
    if args.catalogue:
        report["targeted_workload"]=targeted_workload(args.fixed,args.catalogue)
    write(args.out,report)
    print({k:report[k] for k in ("post_presolve_roots","common_post_presolve_roots","seconds_general_then_specialized")})
