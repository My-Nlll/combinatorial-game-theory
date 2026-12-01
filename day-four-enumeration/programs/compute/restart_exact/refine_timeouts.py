"""Bisect unfinished timed-out leaves of a snapshot-818 exact campaign."""
from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from functools import partial
from pathlib import Path
import signal
import sys
import tempfile
import threading

from compute.common import iter_bits
from compute.restart_exact.solve_campaign import (
    Campaign, connect, coordinator_lock, emit_report, load_targets, solve_leaf,
)


def encode(mask):
    return mask.to_bytes((mask.bit_length()+7)//8, "little")


def decode(blob):
    return int.from_bytes(blob, "little")


class Refinement:
    def __init__(self, campaign, selected):
        self.campaign = campaign
        self.db = campaign.db
        self.selected = selected
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS refinement(
                q INTEGER NOT NULL, id INTEGER NOT NULL, path TEXT NOT NULL, mask BLOB NOT NULL,
                state TEXT NOT NULL, pivot INTEGER, answer TEXT, attempts INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(q,id,path), FOREIGN KEY(q,id) REFERENCES leaves(q,id));
            CREATE INDEX IF NOT EXISTS refinement_queue ON refinement(state);
        """)
        # Only one coordinator can hold the OS lock. A lost worker never writes to SQLite.
        with self.db:
            self.db.execute("UPDATE refinement SET state='pending' WHERE state='running'")

    def children(self, mask, pivot):
        # Included pivot forces its downset in. Excluded pivot forces its upset out.
        return mask & ~self.campaign.down[pivot], mask & ~self.campaign.up[pivot]

    def balance(self, mask, v):
        lo = (self.campaign.down[v] & mask).bit_count()
        hi = (self.campaign.up[v] & mask).bit_count()
        return min(lo,hi), lo+hi, -v

    def split(self, key, mask):
        pivot = max(iter_bits(mask), key=partial(self.balance, mask))
        q, i, path = key
        self.db.execute("UPDATE refinement SET state='split',pivot=? WHERE q=? AND id=? AND path=?", (pivot,*key))
        for branch, child in enumerate(self.children(mask,pivot)):
            if child == mask or child & ~mask:
                raise ValueError(f"nonshrinking split at {key}")
            self.db.execute("INSERT INTO refinement(q,id,path,mask,state) VALUES (?,?,?,?,'pending')",
                            (q,i,path+str(branch),encode(child)))

    def settle(self, key, answer):
        q, i, path = key
        db = self.db
        while True:
            db.execute("UPDATE refinement SET state='done',answer=? WHERE q=? AND id=? AND path=?",
                       (str(answer),q,i,path))
            if not path:
                original, old = db.execute("SELECT mask,answer FROM leaves WHERE q=? AND id=?", (q,i)).fetchone()
                root, = db.execute("SELECT mask FROM refinement WHERE q=? AND id=? AND path=''", (q,i)).fetchone()
                if original != root or (old is not None and int(old) != answer):
                    raise ValueError(f"source leaf conflict at {q}/{i}")
                db.execute("UPDATE leaves SET answer=?,last_result='refined' WHERE q=? AND id=?", (str(answer),q,i))
                self.campaign.finalize(q)
                return
            path = path[:-1]
            blob, pivot, state = db.execute("SELECT mask,pivot,state FROM refinement WHERE q=? AND id=? AND path=?",
                                            (q,i,path)).fetchone()
            if state != "split" or pivot is None:
                raise ValueError(f"invalid pending parent at {q}/{i}/{path}")
            children = db.execute("SELECT path,mask,answer FROM refinement WHERE q=? AND id=? AND path IN (?,?) ORDER BY path",
                                  (q,i,path+"0",path+"1")).fetchall()
            expected = [encode(v) for v in self.children(decode(blob),pivot)]
            if len(children) != 2 or [r[0] for r in children] != [path+"0",path+"1"] or [r[1] for r in children]!=expected:
                raise ValueError(f"incomplete split coverage at {q}/{i}/{path}")
            if any(r[2] is None for r in children):
                return
            answer = sum(int(r[2]) for r in children)

    def initialize(self):
        sql = "SELECT q,id,mask FROM leaves WHERE answer IS NULL AND last_result IN ('timeout','external_timeout')"
        args = ()
        if self.selected is not None:
            sql += " AND q=?"
            args = (self.selected,)
        for q,i,blob in self.db.execute(sql+" ORDER BY q,id",args).fetchall():
            key = (q,i,"")
            mask = decode(blob)
            with self.db:
                self.db.execute("INSERT INTO refinement(q,id,path,mask,state) VALUES (?,?,?,?,'pending')",(*key,blob))
                self.db.execute("UPDATE leaves SET last_result='refining' WHERE q=? AND id=?", (q,i))
                if mask.bit_count() < 2:
                    self.settle(key, 1 << mask.bit_count())
                else:
                    self.split(key,mask)

    def claim(self, limit):
        sql = """SELECT r.q,r.id,r.path,r.mask FROM refinement r
                 JOIN leaves l ON l.q=r.q AND l.id=r.id
                 WHERE r.state='pending' AND l.answer IS NULL"""
        args = []
        if self.selected is not None:
            sql += " AND r.q=?"
            args.append(self.selected)
        # Recent descendants first to finish complete input leaves early.
        sql += " ORDER BY r.rowid DESC LIMIT ?"
        items = self.db.execute(sql,(*args,limit)).fetchall()
        with self.db:
            for q,i,path,_ in items:
                self.db.execute("UPDATE refinement SET state='running' WHERE q=? AND id=? AND path=?", (q,i,path))
        return items

    def work(self, workers, seconds, limit):
        stop = threading.Event()
        pending = {}
        attempts = exact = expanded = 0
        with ThreadPoolExecutor(max_workers=workers) as pool:
            try:
                while True:
                    room = workers-len(pending)
                    if limit is not None:
                        room = min(room,limit-attempts)
                    items = self.claim(room) if room else []
                    for q,i,path,blob in items:
                        mask = decode(blob)
                        key = (q,i,path)
                        if mask.bit_count() < 2:
                            with self.db:
                                self.settle(key,1 << mask.bit_count())
                            continue
                        attempts += 1
                        job = pool.submit(solve_leaf,self.campaign.exe,self.campaign.scratch,self.campaign.coords,
                                          q,f"ref-{attempts}",blob,seconds,stop)
                        pending[job] = (key,mask)
                    if not pending:
                        if items:
                            continue
                        break
                    done, _ = wait(pending, timeout=1, return_when=FIRST_COMPLETED)
                    for job in done:
                        key,mask = pending.pop(job)
                        result, status = job.result()
                        with self.db:
                            self.db.execute("UPDATE refinement SET attempts=attempts+1 WHERE q=? AND id=? AND path=?",key)
                            if result is not None:
                                self.settle(key,int(result))
                                exact += 1
                            elif status in ("timeout","external_timeout"):
                                self.split(key,mask)
                                expanded += 1
                            else:
                                raise RuntimeError(f"unexpected solver status {status}")
            finally:
                stop.set()
                with self.db:
                    self.db.execute("UPDATE refinement SET state='pending' WHERE state='running'")
        print(f"Refinement pass: {attempts} solver calls, {exact} completed subproblems, {expanded} further splits.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("q", help="all or a single target q")
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--solver",type=Path,required=True)
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--seconds",type=int,default=180)
    parser.add_argument("--max-attempts",type=int)
    parser.add_argument("--report",type=Path)
    args = parser.parse_args()
    if args.workers < 1 or args.seconds < 1 or (args.max_attempts is not None and args.max_attempts < 0):
        parser.error("invalid worker, time or attempt limit")
    if not args.db.is_file() or not args.solver.is_file():
        parser.error("an existing campaign database and solver executable are required")
    target, rows, refs, census = load_targets()
    selected = None if args.q=="all" else int(args.q)
    if selected is not None and selected not in rows:
        parser.error("unknown target q")
    with coordinator_lock(args.db):
        db = connect(args.db,rows,refs)
        try:
            with tempfile.TemporaryDirectory(prefix="g4-refine-") as temp:
                campaign = Campaign(db,rows,census,args.solver.resolve(),Path(temp))
                runner = Refinement(campaign,selected)
                runner.initialize()
                runner.work(args.workers,args.seconds,args.max_attempts)
            emit_report(db,target,selected,args.report)
        finally:
            db.close()


if __name__=="__main__":
    signal.signal(signal.SIGTERM,signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        print("Refinement stopped; committed subproblems are available on restart.",file=sys.stderr)
        raise SystemExit(130)
