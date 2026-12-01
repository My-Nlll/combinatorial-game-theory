"""Rebuild the H-root frontier, check its archive, and independently recount sampled leaves.

python -B -m compute.restart_exact.verify_leaf_totals answers.json.gz
Optional --bag and --frontier-solver reuse compiled copies of ideal_bag_dp.cpp
and canonical_frontier.cpp. The latter is an independent ideal-frontier program.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from compute.common import ROOT, iter_bits, read_order
from compute.join_histogram.common import ORDER, load_ideal_masks

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def build(source: str, provided: Path | None, folder: Path, flags=()) -> Path:
    if provided is not None:
        return provided.resolve(strict=True)
    binary = folder / (source + (".exe" if os.name == "nt" else ""))
    subprocess.run([os.environ.get("CXX", "g++"), "-O3", "-march=native", "-std=c++17", *flags,
                    str(Path(__file__).with_name(source + ".cpp")), "-o", str(binary)], check=True, creationflags=NO_WINDOW)
    return binary


def positive_decimal(text):
    if not isinstance(text, str) or re.fullmatch(r"[1-9][0-9]*", text) is None:
        raise ValueError(f"invalid positive decimal answer {text!r}")
    return int(text)


def reconstruct(q, folder):
    root_file = folder / "root.txt"
    subprocess.run([sys.executable, "-B", "-m", "compute.restart_exact.export_ideal_bag_input",
                    str(q), str(root_file)], cwd=ROOT, check=True, creationflags=NO_WINDOW)
    fields = list(map(int, root_file.read_text().split()))
    root_q, n_h, removed, chain_len = fields[:4]
    if root_q != q or chain_len or len(fields) != n_h + 4:
        raise ValueError("unexpected whole-H export")
    coords = load_ideal_masks()
    down, up = read_order(ORDER)
    index = {x:v for v,x in enumerate(coords)}
    # A nonbottom vertex is join-irreducible iff its strict downset is principal.
    principal = set(down)
    generators = [v for v,m in enumerate(down) if (m ^ (1 << v)) in principal]
    if len(generators) != 44:
        raise ValueError("join-irreducible count")
    kernel = down[q]
    for v in generators:
        if down[q] & (1 << v):
            kernel &= ~down[v]
    expected_deleted = sorted(v for v in iter_bits(kernel) if not (kernel & ~(down[v] | up[v])))
    if (kernel.bit_count()!=n_h or {coords[v] for v in iter_bits(kernel)}!=set(fields[4:])
            or removed!=len(expected_deleted)):
        raise ValueError("coordinate export does not match independently reconstructed H")
    return root_file, kernel, expected_deleted, coords, index, down, up


def read_plan(bag, root_file, q, n, kernel, index, coords, archive):
    cut = archive["frontier"]
    if cut != 270:
        raise ValueError("this archive protocol uses frontier 270")
    summary = subprocess.check_output([str(bag), str(root_file), "frontier", str(cut)], text=True, creationflags=NO_WINDOW).split()
    stats = dict(zip(summary[::2], summary[1::2]))
    count = int(stats["distinct_leaves"])
    answers = [positive_decimal(text) for text in archive["answers"]]
    if len(answers)!=count or int(stats["q"])!=q or int(stats["cutoff"])!=cut:
        raise ValueError("archive length or planner identity mismatch")
    raw_weights = archive.get("multiplicities")
    if raw_weights is None:
        weights = [1]*count
    elif isinstance(raw_weights,list) and len(raw_weights)==count and all(type(x) is int and x>0 for x in raw_weights):
        weights = raw_weights
    else:
        raise ValueError("invalid multiplicity vector")
    if sum(weights)!=int(stats["leaf_occurrences"]):
        raise ValueError("incorrect total multiplicity")
    have = set()
    masks = []
    digest = hashlib.sha256()
    with subprocess.Popen([str(bag),str(root_file),"frontier",str(cut),"all"],
                          stdout=subprocess.PIPE,text=True,encoding="ascii",creationflags=NO_WINDOW) as plan:
        assert plan.stdout is not None
        try:
            for i in range(count):
                header = plan.stdout.readline().split()
                if header and header[0]=="TASK":
                    if header != ["TASK",str(i),str(weights[i])]:
                        raise ValueError(f"incorrect leaf ID or multiplicity at {i}")
                    header = plan.stdout.readline().split()
                elif count!=1 or weights[i]!=int(stats["leaf_occurrences"]):
                    raise ValueError("missing leaf frame")
                if len(header)!=4:
                    raise ValueError("truncated leaf frame")
                rq,size,offset,chain = map(int,header)
                if rq!=q or offset or chain or not 0<=size<=min(n,cut):
                    raise ValueError(f"invalid planner leaf header at {i}")
                values = [int(plan.stdout.readline()) for _ in range(size)]
                digest.update((f"{i},{weights[i]}:"+",".join(map(str,sorted(values)))+"\n").encode("ascii"))
                mask=0
                for x in values:
                    mask |= 1<<index[x]
                if mask.bit_count()!=size or mask & ~kernel or mask in have:
                    raise ValueError(f"invalid/duplicate leaf mask at {i}")
                if answers[i] > (1<<size):
                    raise ValueError(f"answer exceeds the powerset at {i}")
                have.add(mask)
                masks.append(mask)
            if plan.stdout.read().strip() or plan.wait()!=0:
                raise ValueError("extraneous output or failed planner")
        except BaseException:
            plan.kill()
            raise
    got = digest.hexdigest()
    expected = archive.get("plan_digest")
    if expected is not None and expected!=got:
        raise ValueError(f"plan_digest mismatch: received {expected}, rebuilt {got}")
    return masks, answers, weights, got


def frontier_input(mask, coords, down):
    vertices=sorted(iter_bits(mask), key=lambda v:(coords[v].bit_count(),coords[v]))
    local={v:i for i,v in enumerate(vertices)}
    # Recompute the transitive reduction on the actual residual. A globally
    # adjacent pair is sufficient only when the residual is order-convex.
    lines=[]
    reverse=vertices[::-1]
    for j in vertices:
        lower=(down[j]&mask) ^ (1<<j)
        for i in reverse:
            if lower & (1<<i):
                lines.append(f"{local[i]} {local[j]}\n")
                lower &= ~down[i]
                if not lower:
                    break
    return (f"0 {len(vertices)} {len(lines)}\n" +
            " ".join(str(coords[v]) for v in vertices) + "\n" + "".join(lines))


def exact_sample(mask, program, args, coords, down, up):
    """Use canonical frontier; if its table overflows, condition on one ideal bit."""
    expires = time.monotonic()+args.seconds
    calls = 0
    maximum = 0
    todo = [mask]
    total = 0
    while todo:
        part = todo.pop()
        if part==0:
            total+=1
            continue
        remaining = expires-time.monotonic()
        if remaining<=0 or calls>=args.max_calls:
            return None,calls,maximum
        calls+=1
        try:
            result=subprocess.run([str(program),str(args.states)], input=frontier_input(part,coords,down),
                                  capture_output=True,text=True,timeout=max(0.01,remaining),check=True,creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            return None,calls,maximum
        fields=dict(t.split("=",1) for t in result.stdout.split() if "=" in t)
        if int(fields["n"])!=part.bit_count() or fields["v"]!="0":
            raise ValueError("independent solver returned the wrong instance")
        maximum=max(maximum,int(fields["peak"]))
        if fields["ans"]!="OPEN":
            total+=positive_decimal(fields["ans"])
            continue
        def score(v):
            above=(part&up[v]).bit_count()
            below=(part&down[v]).bit_count()
            return min(above,below), above+below, -v
        pivot=max(iter_bits(part),key=score)
        # Ideals split disjointly on pivot membership. Both residuals count
        # independently even if their masks coincide.
        children=[part&~down[pivot],part&~up[pivot]]
        todo.extend(sorted(children,key=int.bit_count))
    return total,calls,maximum


def sample_groups(masks,goal,coords):
    ordered=sorted(range(len(masks)),key=lambda i:(masks[i].bit_count(),i))
    def score(i):
        bins={}
        for v in iter_bits(masks[i]):
            rank = coords[v].bit_count()
            bins[rank]=bins.get(rank,0)+1
        return max(bins.values(),default=0), sum(k*k for k in bins.values()), i
    for s in range(goal):
        group=ordered[s*len(masks)//goal:(s+1)*len(masks)//goal]
        yield (masks[group[0]].bit_count(),masks[group[-1]].bit_count(),
               sorted(group,key=score))


def supplement_empty(checks, masks, answers, coords, down, up, program, args):
    """If a stratified check was the empty leaf, also test a median-size nonempty leaf in that stratum."""
    extra=[]
    groups=list(sample_groups(masks,len(checks),coords))
    for check in checks:
        if check.get("vertices")!=0:
            continue
        lo,hi,group=groups[check["group"]]
        nonempty=[i for i in group if masks[i]]
        if not nonempty:
            continue
        sizes=sorted(masks[i].bit_count() for i in nonempty)
        median=sizes[len(sizes)//2]
        # Stable ties retain the answer-independent rank-profile priority.
        nonempty.sort(key=lambda i:abs(masks[i].bit_count()-median))
        for i in nonempty[:args.candidates]:
            start=time.monotonic()
            value,calls,peak=exact_sample(masks[i],program,args,coords,down,up)
            entry={"group":check["group"],"size_band":[lo,hi],"id":i,"vertices":masks[i].bit_count(),
                   "calls":calls,"peak_frontier_states":peak,"seconds":round(time.monotonic()-start,3)}
            if value is None:
                extra.append({**entry,"status":"timeout"})
                continue
            if value!=answers[i]:
                raise ArithmeticError(f"supplementary leaf {i}: archive {answers[i]}, independent solver {value}")
            extra.append({**entry,"verified_answer":str(value)})
            break
    return extra


def verify(args):
    with gzip.open(args.archive,"rt",encoding="utf-8") as stream:
        archive=json.load(stream)
    q=archive["q"]
    if type(q) is not int or not 0<=q<1474:
        raise ValueError("invalid root q")
    with tempfile.TemporaryDirectory(prefix="g4-leaf-replay-") as scratch:
        folder=Path(scratch)
        bag=build("ideal_bag_dp",args.bag,folder)
        independent=build("canonical_frontier",args.frontier_solver,folder)
        root,kernel,deleted,coords,index,down,up=reconstruct(q,folder)
        if archive["n_h"]!=kernel.bit_count():
            raise ValueError("n_h is the untrimmed H size")
        removed=archive["removed"]
        if isinstance(removed,list):
            valid=all(type(v) is int for v in removed) and sorted(removed)==deleted
        else:
            valid=type(removed) is int and removed==len(deleted)
        if not valid:
            raise ValueError("removed offset or indices disagree with the Hasse order")
        masks,answers,weights,digest=read_plan(bag,root,q,archive["n_h"],kernel,index,coords,archive)
        h=sum(v*w for v,w in zip(answers,weights))
        checks=[];timeouts=[]
        need=min(args.samples,len(masks))
        for lo,hi,candidates in sample_groups(masks,need,coords):
            group=len(checks)
            for i in candidates[:args.candidates]:
                began=time.monotonic()
                value,calls,peak=exact_sample(masks[i],independent,args,coords,down,up)
                record={"group":group,"size_band":[lo,hi],"id":i,"vertices":masks[i].bit_count(),
                        "calls":calls,"peak_frontier_states":peak,"seconds":round(time.monotonic()-began,3)}
                if value is None:
                    timeouts.append(record)
                    continue
                if value!=answers[i]:
                    raise ArithmeticError(f"leaf {i}: archive {answers[i]}, independent solver {value}")
                checks.append({**record,"verified_answer":str(value)})
                break
            else:
                checks.append({"group":group,"size_band":[lo,hi],"status":"open"})
        supplemental=supplement_empty(checks,masks,answers,coords,down,up,independent,args)
    ok=sum("verified_answer" in x for x in checks)
    return {"status":"coverage_and_sample_verified" if ok==need else "sample_incomplete",
            "q":q,"n_h":kernel.bit_count(),"removed":deleted,"frontier":archive["frontier"],
            "distinct_leaves":len(answers),"leaf_occurrences":sum(weights),
            "plan_digest":digest,"archive_supplied_digest":"plan_digest" in archive,
            "H_total":str(h),"trimmed_total":str(h-len(deleted)),
            "requested_checks":need,"completed_checks":ok,"checks":checks,"timeouts":timeouts,
            "supplemental_checks":supplemental}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("--bag",type=Path)
    parser.add_argument("--frontier-solver",type=Path)
    parser.add_argument("--samples",type=int,default=12)
    parser.add_argument("--candidates",type=int,default=4)
    parser.add_argument("--seconds",type=float,default=12,
                        help="Total wall budget per independent candidate, including any conditioned children")
    parser.add_argument("--states",type=int,default=250000)
    parser.add_argument("--max-calls",type=int,default=63)
    args=parser.parse_args()
    if min(args.samples,args.candidates,args.seconds,args.states,args.max_calls)<=0:
        parser.error("budgets and sample counts must be positive")
    if os.name=="nt":
        from compute.rank_lower.memory import BatchMemoryJob
        memory=BatchMemoryJob(750_000_000)
        if not memory.enforced:
            raise SystemExit(memory.error)
    result=verify(args)
    print(json.dumps(result))
    if result["status"]!="coverage_and_sample_verified":
        raise SystemExit(3)


if __name__=="__main__":
    main()
