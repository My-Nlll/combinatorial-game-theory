"""Recompute from the published day-three forms in an empty output directory."""
import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
import gzip
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time

from evaluate import read, write
from order import Order
from traces import easy_masks, plan

SOURCE = Path(__file__).resolve().parents[1]/"compute/restart_exact/ideal_bag_dp.cpp"
CUTOFF = 270
BATCH = 12
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def host():
    cpu = Path("/proc/cpuinfo")
    model = next((l.split(":",1)[1].strip() for l in cpu.read_text().splitlines()
                  if l.startswith("model name")),None) if cpu.exists() else platform.processor()
    cg = Path("/sys/fs/cgroup")
    limits={n:(cg/n).read_text().strip() for n in ("cpu.max","memory.max","memory.peak") if (cg/n).is_file()}
    for key,name in (("memory.max","memory/memory.limit_in_bytes"),("memory.peak","memory/memory.max_usage_in_bytes")):
        if key not in limits and (cg/name).is_file(): limits[key]=(cg/name).read_text().strip()
    if "cpu.max" not in limits and (cg/"cpu/cpu.cfs_quota_us").is_file():
        limits["cpu.max"]=" ".join((cg/"cpu"/name).read_text().strip() for name in ("cpu.cfs_quota_us","cpu.cfs_period_us"))
    return {"cpu_model":model,"system":platform.platform(),"python":platform.python_version(),
            "compiler":subprocess.check_output(["g++","--version"],text=True,creationflags=NO_WINDOW).splitlines()[0],
            "libraries":{n:importlib.metadata.version(n) for n in ("igraph","python-flint")},
            **limits}


def compile_binaries(folder):
    suffix = ".exe" if os.name=="nt" else ""
    paths = [folder/("planner"+suffix),folder/("worker"+suffix)]
    flags = ["-O3","-march=native","-std=c++17","-DG4_CHECK_COUNTS","-DG4_AUDIT_CHAINS"]
    for exe,extra in zip(paths,([],["-DG4_MAX_VERTICES=320"])):
        subprocess.run(["g++",*flags,*extra,str(SOURCE),"-o",str(exe)],check=True,creationflags=NO_WINDOW)
    return paths


def easy_counts(p, worker):
    masks = easy_masks(p)
    payload = "".join(f"{i} {p.payload(m)}" for i,m in enumerate(masks))
    lines = subprocess.check_output([str(worker),"--stream"],input=payload,text=True,creationflags=NO_WINDOW).splitlines()
    values = {}
    for i,line in enumerate(lines):
        key,value,work = map(int,line.split())
        if key!=i or value<1 or work<0:
            raise ValueError("invalid presolve output")
        values[hex(masks[i])] = str(value)
    if len(values)!=len(masks):
        raise ValueError("incomplete presolve")
    return values


def pack(planner, path, size):
    if size<=CUTOFF:
        return [(b"f"*(size//4) + (format((1<<(size%4))-1,"x").encode() if size%4 else b"")) or b"0"]
    raw = subprocess.check_output([str(planner),str(path),"frontier-pack",str(CUTOFF)],creationflags=NO_WINDOW)
    rows = raw.splitlines()
    if not rows or any(len(m)!=(size+3)//4 for m in rows):
        raise ValueError("invalid outer partition")
    return rows


def count_batch(worker, path, r, tasks):
    data = b"".join(str(i).encode()+b" "+m+b"\n" for i,m in tasks)
    lines = subprocess.check_output([str(worker),str(path),"batch-leaves"],input=data,creationflags=NO_WINDOW).splitlines()
    if len(lines)!=len(tasks):
        raise ValueError("incomplete batch")
    records = []
    for (expected,_),line in zip(tasks,lines):
        i,value,rows = map(int,line.split())
        if not (i==expected and value>0 and rows>=0):
            raise ValueError("invalid numerical record")
        records.append([r,i,str(value),rows])
    return records


def run(out, workers, shard, shards, mode, carry=None):
    out.mkdir(parents=True,exist_ok=True)
    if list(out.iterdir()):
        raise ValueError("the independent run requires an empty destination")
    started = time.monotonic()
    cpu0 = os.times()
    info = {"start_utc":stamp(),"workers":workers,"shard":shard,"shards":shards,"mode":mode,
            "cutoff":CUTOFF,"batch":BATCH,"host":host()}
    skipped={}
    prior_pages=prior_received=0
    if carry is not None:
        if (carry["shard"],carry["shards"],carry["batch"],carry["cutoff"])!=(shard,shards,BATCH,CUTOFF):
            raise ValueError("checkpoint partition differs")
        prior_pages,prior_received=carry["pages"],carry["received"]
        skipped={int(r):int(v,16) for r,v in carry["finished_batches"].items()}
        info["carried_pages"],info["carried_values"]=prior_pages,prior_received
        write(out/"carry.json.gz",carry)
    write(out/"start.json",info)
    with tempfile.TemporaryDirectory(prefix="day4-fresh-") as temp:
        tmp = Path(temp)
        planner,worker = compile_binaries(tmp)
        info["compile_seconds"] = time.monotonic()-started
        t = time.monotonic()
        p = Order()
        easy = easy_counts(p,worker)
        write(out/"easy.json.gz",easy)
        info["presolve_seconds"] = time.monotonic()-t
        basis = plan(mode,[int(m,16) for m in easy])
        write(out/"basis.json.gz",basis)
        t = time.monotonic()
        catalogue = []
        skipped_values=0
        def batches():
            nonlocal skipped_values
            for r,(_,hexmask,_) in enumerate(basis["measured"]):
                if hexmask in easy:
                    catalogue.append(0)
                    continue
                m = int(hexmask,16)
                path = tmp/f"r{r}.in"
                path.write_text(p.payload(m),encoding="ascii")
                leaves = pack(planner,path,m.bit_count())
                catalogue.append(len(leaves))
                for start in range(0,len(leaves),BATCH):
                    if (r+start//BATCH)%shards==shard:
                        if (skipped.get(r,0)>>(start//BATCH))&1:
                            skipped_values+=min(BATCH,len(leaves)-start)
                            continue
                        yield path,r,list(enumerate(leaves[start:start+BATCH],start))
        pages,received,pending,buffer = prior_pages,prior_received,set(),[]
        def flush():
            nonlocal pages,received
            if buffer:
                write(out/f"page-{pages:05d}.json.gz",buffer)
                pages += 1
                received += len(buffer)
                buffer.clear()
            write(out/"progress.json",{"pages":pages,"received":received,"roots_planned":len(catalogue),
                                      "total_roots":len(basis["measured"]),"elapsed":time.monotonic()-started})
        last = time.monotonic()
        with ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = iter(batches())
            more = True
            while pending or more:
                while more and len(pending)<workers*3:
                    job = next(jobs,None)
                    if job is None:
                        more=False
                    else:
                        pending.add(pool.submit(count_batch,worker,*job))
                if pending:
                    done,pending = wait(pending,timeout=10,return_when=FIRST_COMPLETED)
                    for future in done:
                        buffer.extend(future.result())
                if len(buffer)>=4096 or time.monotonic()-last>=45:
                    flush()
                    last=time.monotonic()
            flush()
        if skipped_values!=prior_received:
            raise ValueError("checkpoint skip count differs from the regenerated catalogue")
        write(out/"catalogue.json",catalogue)
        info["count_seconds"] = time.monotonic()-t
    cpu = os.times()
    info.update(end_utc=stamp(),elapsed_seconds=time.monotonic()-started,pages=pages,received=received,
                cpu_seconds=sum(cpu[:4])-sum(cpu0[:4]),children_user_seconds=cpu.children_user-cpu0.children_user,
                children_system_seconds=cpu.children_system-cpu0.children_system,host=host())
    write(out/"complete.json",info)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out",type=Path)
    cli.add_argument("--workers",type=int,default=1)
    cli.add_argument("--shard",type=int,default=0)
    cli.add_argument("--shards",type=int,default=1)
    cli.add_argument("--mode",choices=("fixed","multi"),default="fixed")
    cli.add_argument("--carry",type=Path,help="completed batch positions from this independent run")
    args=cli.parse_args()
    if not 0<=args.shard<args.shards or args.workers<1:
        cli.error("invalid worker or shard count")
    run(args.out,args.workers,args.shard,args.shards,args.mode,read(args.carry) if args.carry else None)
