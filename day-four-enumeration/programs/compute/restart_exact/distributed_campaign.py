"""Run one disjoint residue class of the snapshot-818 leaf catalogue."""
import argparse
import gzip
import json
import os
from pathlib import Path
import random
import tempfile
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

from compute.restart_exact.refine_timeouts import Refinement
from compute.restart_exact.solve_campaign import (
    Campaign, EVIDENCE, connect, coordinator_lock, load_targets, solve_leaf,
)

PAGE = 768

def publish(path, contents):
    stage = path.with_suffix(path.suffix + ".tmp")
    stage.write_bytes(contents)
    os.replace(stage, path)

def run(args):
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    parts = work / "parts"
    parts.mkdir(exist_ok=True)
    database = work / "campaign.sqlite"
    clock = time.monotonic()
    def status(phase, **values):
        info = dict(shard=args.shard, shards=args.shards, phase=phase, elapsed=round(time.monotonic()-clock, 2), **values)
        publish(work/"state.json", json.dumps(info).encode())

    with coordinator_lock(database), tempfile.TemporaryDirectory(dir=work) as temp:
        status("catalogue")
        _, rows, refs, census = load_targets()
        db = connect(database, rows, refs)
        campaign = Campaign(db, rows, census, args.solver.resolve(), Path(temp))
        try:
            campaign.import_bundle(EVIDENCE/"restart-20261130"/"leaves")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS completions(seq INTEGER PRIMARY KEY, q INTEGER, id INTEGER, UNIQUE(q,id));
                CREATE TRIGGER IF NOT EXISTS record_completion AFTER UPDATE OF answer ON leaves
                WHEN OLD.answer IS NULL AND NEW.answer IS NOT NULL AND NEW.last_result IN ('complete','refined')
                BEGIN INSERT INTO completions(q,id) VALUES(NEW.q,NEW.id); END;
            """)
            identity = f"{args.shard}/{args.shards}"
            with db:
                db.execute("INSERT OR IGNORE INTO metadata VALUES ('distributed_shard',?)", (identity,))
            if db.execute("SELECT value FROM metadata WHERE key='distributed_shard'").fetchone() != (identity,):
                raise ValueError("shard does not match this checkpoint")
            assigned, initial = db.execute(
                "SELECT count(*),sum(last_result='imported') FROM leaves WHERE id % ? = ?",
                (args.shards,args.shard)).fetchone()
            total = assigned - (initial or 0)
            published = 0
            def checkpoint(final=False, phase="count"):
                nonlocal published
                solved = db.execute("SELECT count(*) FROM completions").fetchone()[0]
                while (published+1)*PAGE <= solved or final and published*PAGE < solved:
                    a=published*PAGE
                    values=db.execute("""SELECT l.q,l.id,l.answer FROM completions c
                        JOIN leaves l ON l.q=c.q AND l.id=c.id WHERE c.seq>? AND c.seq<=? ORDER BY c.seq""",
                                      (a,min(a+PAGE,solved))).fetchall()
                    if len(values)!=min(PAGE,solved-a):
                        raise ValueError("completion sequence has a gap")
                    name=parts/f"{published:05}.json.gz"
                    if not name.exists():
                        publish(name,gzip.compress(json.dumps(values,separators=(",",":")).encode(),mtime=0))
                    published+=1
                status(phase,solved=solved,total=total,pages=published,imported=initial)
                return solved

            jobs=db.execute("""SELECT q,id,mask FROM leaves
                WHERE id % ? = ? AND answer IS NULL AND
                coalesce(last_result,'') NOT IN ('timeout','external_timeout','refining')""",
                            (args.shards,args.shard)).fetchall()
            random.Random(818+args.shard).shuffle(jobs)
            checkpoint()
            todo=iter(jobs); pending={}; stop=threading.Event(); last=time.monotonic()
            with ThreadPoolExecutor(max_workers=args.workers) as pool:
                try:
                    while True:
                        for q,i,mask in todo:
                            f=pool.submit(solve_leaf,campaign.exe,campaign.scratch,campaign.coords,q,i,mask,args.seconds,stop)
                            pending[f]=(q,i)
                            if len(pending)>=args.workers: break
                        if not pending: break
                        done,_=wait(pending,return_when=FIRST_COMPLETED)
                        with db:
                            for f in done:
                                q,i=pending.pop(f);answer,kind=f.result()
                                db.execute("UPDATE leaves SET answer=?,last_result=?,attempts=attempts+1 WHERE q=? AND id=? AND answer IS NULL",
                                           (answer,kind,q,i))
                        if time.monotonic()-last>=15:
                            checkpoint();last=time.monotonic()
                finally:
                    stop.set()
            checkpoint(phase="refine")
            refiner=Refinement(campaign,None)
            refiner.initialize()
            refiner.work(args.workers,30,None)
            if db.execute("SELECT count(*) FROM leaves WHERE id%?=? AND answer IS NULL",(args.shards,args.shard)).fetchone()[0]:
                raise ValueError("unfinished leaves after refinement")
            if checkpoint(final=True,phase="complete")!=total:
                raise ValueError("completed partition and expected coverage differ")
        finally:
            db.close()

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("shard",type=int);ap.add_argument("shards",type=int)
    ap.add_argument("--solver",type=Path,required=True);ap.add_argument("--work",type=Path,default=Path("work"))
    ap.add_argument("--workers",type=int,default=32);ap.add_argument("--seconds",type=int,default=180)
    args=ap.parse_args()
    if not 0<=args.shard<args.shards or min(args.workers,args.seconds)<1:ap.error("invalid partition or budget")
    run(args)
