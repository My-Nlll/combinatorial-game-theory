"""Direct, overflow-checked recounts from induced orders, independent of the affine system."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from compute.common import INTERFACE,read_json
from compute.restart_exact.collect_shards import OUT
from compute.restart_exact.export_ideal_bag_input import full_kernel, load_geometry
from compute.restart_exact.order_witnesses import claims
from compute.restart_exact.solve_campaign import EVIDENCE,field,input_text


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    select=cli.add_mutually_exclusive_group(required=True)
    select.add_argument("--q",type=int,choices=range(1474),metavar="0..1473")
    select.add_argument("--trace-constants",action="store_true")
    select.add_argument("--blocks",action="store_true",help="recount the two factors of the arithmetic bound")
    select.add_argument("--all-masses",action="store_true")
    select.add_argument("--anchors",action="store_true",help="recount the 994 frozen masses and the 54 whole-kernel references")
    cli.add_argument("--compiler",default=os.environ.get("CXX","g++"))
    cli.add_argument("--report",type=Path,help="write the completed numerical checks to JSON")
    args=cli.parse_args()
    if os.name=="nt":
        from compute.rank_lower.memory import BatchMemoryJob
        memory=BatchMemoryJob(1_500_000_000)
        if not memory.enforced:
            raise RuntimeError(memory.error)
    down,up,coords,gen=load_geometry()
    if args.trace_constants:
        _,jobs=claims(down,up,coords,sum(1<<j for j in gen))
    elif args.blocks:
        partition=read_json(INTERFACE/"structure.json")["partition"]
        jobs={i:(sum(1<<v for v,b in enumerate(partition["blocks"]) if b==i),int(n))
              for i,n in enumerate(partition["exact_antichain_counts"])}
    else:
        masses=read_json(OUT/"exact-results.json")["join_masses"]
        selected=range(len(down)) if args.all_masses else [args.q]
        if args.anchors:
            base=read_json(INTERFACE/"section_bounds.json")["rows"]
            refs=read_json(EVIDENCE/"restart-20261130/crosschecked-kernels.json")["rows"]
            selected=sorted({q for q,r in enumerate(base) if r["d"]["exact"] is not None}
                            | {r["q"] for r in refs if r["provenance"]!="complete_chain_prefix_leaf_partition"})
            if len(selected)!=1048:
                raise ValueError("unexpected anchor census")
        # The exceptional bottom mass is one. Its empty residual has one ideal.
        jobs={q:(full_kernel(q,down,gen) if coords[q] else 0,int(masses[q]))
              for q in selected}
    records=[]
    with tempfile.TemporaryDirectory(prefix="g4-direct-") as tmp:
        folder=Path(tmp)
        exe=folder/("bag.exe" if os.name=="nt" else "bag")
        source=Path(__file__).with_name("ideal_bag_dp.cpp")
        subprocess.run([args.compiler,"-std=c++17","-O3","-march=native","-DG4_CHECK_COUNTS",str(source),"-o",str(exe)],check=True)
        problem=folder/"kernel.txt"
        cache={}
        for key,(mask,expected) in jobs.items():
            if mask not in cache:
                problem.write_text(input_text(key,mask,coords),encoding="ascii")
                cmd=[str(exe),str(problem),"100000","fill","hybrid","1400000","12","1000000000"]
                raw=subprocess.check_output(cmd,text=True)
                if " complete " not in raw or field(raw,"q")!=key or field(raw,"vertices")!=mask.bit_count():
                    raise ValueError(f"incomplete direct count {key}")
                cache[mask]=field(raw,"a_H")
            if cache[mask]!=expected:
                raise ValueError(f"direct count disagrees at {key}: {cache[mask]} vs {expected}")
            records.append([key,mask.bit_count(),str(cache[mask])])
            print(f"{key} {mask.bit_count()} {expected}",flush=True)
    print(f"PASS {len(jobs)} entries, {len(cache)} distinct induced orders counted.")
    if args.report:
        args.report.write_text(json.dumps({"arithmetic":"checked uint128", "distinct_masks":len(cache),
                                           "rows":records},separators=(",",":"))+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
