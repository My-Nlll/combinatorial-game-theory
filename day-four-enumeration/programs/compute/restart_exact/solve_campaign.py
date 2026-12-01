"""Resume the snapshot-818 exact g4 campaign. See programs/README.md."""
from __future__ import annotations

import argparse
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
import gzip
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

from compute.common import ROOT, iter_bits, read_json
from compute.restart_exact.export_ideal_bag_input import full_kernel, load_geometry

EVIDENCE = ROOT / "evidence"
FRONTIER = 270
CREATE_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def load_targets():
    target = read_json(EVIDENCE / "restart-exact-target-20261130.json")
    cross = read_json(EVIDENCE / "restart-20261130" / "crosschecked-kernels.json")
    census = read_json(EVIDENCE / "restart-20261130" / "leaf-census.json")
    if any(x["snapshot"] != 818 for x in (target, cross, census)):
        raise ValueError("incompatible snapshot")
    refs = {}
    for entry in cross["rows"]:
        q, value = entry["q"], int(entry["a_trimmed"])
        if refs.setdefault(q, value) != value:
            raise ValueError(f"reference counts disagree at {q}")
    rows = {row[0]: row for row in target["targets"]}
    if len(rows) != 231 or not refs.keys() <= rows.keys() or census["cutoff_vertices"] != FRONTIER:
        raise ValueError("unexpected target table or frontier")
    return target, rows, refs, census["root_id_to_distinct_leaves"]


@contextmanager
def coordinator_lock(path):
    # Both OS locks release when a coordinator exits, including an unclean exit.
    with Path(str(path) + ".lock").open("a+b") as handle:
        if not handle.tell():
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("another coordinator owns this campaign database") from exc
        yield


def connect(path, rows, refs):
    db = sqlite3.connect(path)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS roots(
            q INTEGER PRIMARY KEY,n_h INTEGER NOT NULL,removed INTEGER NOT NULL,
            weight TEXT NOT NULL,reference TEXT,leaf_count INTEGER,occurrences INTEGER,
            computed TEXT);
        CREATE TABLE IF NOT EXISTS leaves(
            q INTEGER NOT NULL REFERENCES roots(q),id INTEGER NOT NULL,mult INTEGER NOT NULL,
            mask BLOB NOT NULL,answer TEXT,attempts INTEGER NOT NULL DEFAULT 0,last_result TEXT,
            PRIMARY KEY(q,id)) WITHOUT ROWID;
    """)
    schema = "snapshot818-full-H-frontier270-ideal-bag-v1"
    with db:
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('scheme',?)", (schema,))
        if db.execute("SELECT value FROM metadata WHERE key='scheme'").fetchone() != (schema,):
            raise ValueError("campaign schema or decomposition mismatch")
        for q, row in rows.items():
            spec = (row[2], len(row[4]), str(row[-1]))
            if row[2] - len(row[4]) != row[3]:
                raise ValueError(f"invalid trim offset at q={q}")
            db.execute("INSERT OR IGNORE INTO roots(q,n_h,removed,weight) VALUES (?,?,?,?)", (q, *spec))
            previous = db.execute("SELECT n_h,removed,weight,reference,computed FROM roots WHERE q=?", (q,)).fetchone()
            if previous[:3] != spec:
                raise ValueError(f"root specification changed at {q}")
            if q in refs:
                ref = str(refs[q])
                if any(x is not None and x != ref for x in previous[3:]):
                    raise ValueError(f"stored result conflicts with reference at {q}")
                db.execute("UPDATE roots SET reference=? WHERE q=?", (ref, q))
        if db.execute("SELECT count(*) FROM roots").fetchone()[0] != len(rows):
            raise ValueError("database contains targets outside the formula")
    return db


def input_text(q, mask, coordinates, offset=0):
    return f"{q} {mask.bit_count()} {offset} 0\n" + "".join(f"{coordinates[i]}\n" for i in iter_bits(mask))


def field(output, key):
    match = re.search(r"(?:^|\s)" + key + r"\s+(\d+)(?=\s|$)", output)
    if not match:
        raise ValueError(f"missing {key} in counter output: {output[:200]}")
    return int(match.group(1))


class Campaign:
    def __init__(self, db, rows, census, exe, scratch):
        self.db, self.rows, self.census, self.exe, self.scratch = db, rows, census, exe, scratch
        self.down, self.up, self.coords, self.generators = load_geometry()
        self.by_coord = {value: i for i, value in enumerate(self.coords)}

    def prepare(self, q):
        db = self.db
        if db.execute("SELECT leaf_count FROM roots WHERE q=?", (q,)).fetchone()[0] is not None:
            return
        row = self.rows[q]
        root = full_kernel(q, self.down, self.generators)
        if root.bit_count() != row[2]:
            raise ValueError(f"geometry mismatch at {q}")
        source = self.scratch / f"root-{q}.txt"
        source.write_text(input_text(q, root, self.coords, len(row[4])), encoding="ascii")
        base = [str(self.exe), str(source), "frontier", str(FRONTIER)]
        summary = subprocess.check_output(base, text=True, creationflags=CREATE_FLAGS)
        count, occurrences = field(summary, "distinct_leaves"), field(summary, "leaf_occurrences")
        if field(summary, "q") != q or field(summary, "cutoff") != FRONTIER or count < 1 or occurrences < count:
            raise ValueError(f"invalid frontier summary at {q}")
        if str(q) in self.census and count != self.census[str(q)]:
            raise ValueError(f"frontier differs from frozen census at {q}")
        # Stream the catalogue. A full root dump can be substantially larger than its masks.
        proc = subprocess.Popen(base + ["all"], stdout=subprocess.PIPE, text=True,
                                encoding="ascii", creationflags=CREATE_FLAGS)
        total = 0
        seen = set()
        try:
            with db:
                for index in range(count):
                    line = proc.stdout.readline().split()
                    if count == 1:
                        mult = occurrences  # The C++ singleton form omits the TASK line.
                    else:
                        if len(line) != 3 or line[:2] != ["TASK", str(index)]:
                            raise ValueError(f"invalid frontier ID at {q}/{index}")
                        mult = int(line[2])
                        line = proc.stdout.readline().split()
                    if len(line) != 4 or line[0] != str(q) or line[2:] != ["0", "0"] or mult < 1:
                        raise ValueError(f"invalid leaf header at {q}/{index}")
                    n = int(line[1])
                    if not 0 <= n <= FRONTIER:
                        raise ValueError(f"invalid leaf size at {q}/{index}")
                    mask = 0
                    for _ in range(n):
                        mask |= 1 << self.by_coord[int(proc.stdout.readline())]
                    if mask.bit_count() != n or mask & ~root or mask in seen:
                        raise ValueError(f"duplicate or invalid leaf at {q}/{index}")
                    seen.add(mask)
                    total += mult
                    blob = mask.to_bytes((mask.bit_length()+7)//8, "little")
                    db.execute("INSERT INTO leaves(q,id,mult,mask) VALUES (?,?,?,?)", (q, index, mult, blob))
                if proc.stdout.read().strip() or proc.wait() != 0 or total != occurrences:
                    raise ValueError(f"incomplete frontier or multiplicity discrepancy at {q}")
                db.execute("UPDATE roots SET leaf_count=?,occurrences=? WHERE q=?", (count, total, q))
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()
            source.unlink(missing_ok=True)
        print(f"q={q} prepared {count} distinct leaves, {total} occurrences", flush=True)

    def import_certificate(self, path, skip_exact=False, quiet=False):
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8-sig") as stream:
            data = json.load(stream)
        q = data["q"]
        if type(q) is not int or q not in self.rows or data["frontier"] != FRONTIER:
            raise ValueError(f"incompatible leaf certificate {path}")
        row = self.rows[q]
        removed = data["removed"]
        valid_removed = (sorted(removed) == sorted(row[4]) if isinstance(removed, list)
                         else type(removed) is int and removed == len(row[4]))
        if data["n_h"] != row[2] or not valid_removed:
            raise ValueError(f"certificate root or offset mismatch in {path}")
        if skip_exact:
            ref, computed = self.db.execute("SELECT reference,computed FROM roots WHERE q=?", (q,)).fetchone()
            if ref is not None or computed is not None:
                return 0
        self.prepare(q)
        size, occurrences = self.db.execute("SELECT leaf_count,occurrences FROM roots WHERE q=?", (q,)).fetchone()
        answers, mults = data["answers"], data.get("multiplicities")
        if not isinstance(answers, list) or len(answers) != size:
            raise ValueError(f"certificate coverage mismatch in {path}")
        if mults is None:
            # All stored multiplicities are positive, so this equality determines every one.
            if occurrences != size:
                raise ValueError(f"missing nonunit multiplicities in {path}")
        else:
            if not isinstance(mults, list) or len(mults) != size:
                raise ValueError(f"invalid multiplicities in {path}")
            stored = self.db.execute("SELECT id,mult FROM leaves WHERE q=? ORDER BY id", (q,))
            for i, mult in stored:
                if type(mults[i]) is not int or mults[i] != mult:
                    raise ValueError(f"multiplicity conflict at {q}/{i}")
        added = 0
        with self.db:
            for i, value in enumerate(answers):
                if value is None:
                    continue
                if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]*", value):
                    raise ValueError(f"invalid exact count at {q}/{i}")
                record = self.db.execute("SELECT mask,answer FROM leaves WHERE q=? AND id=?", (q,i)).fetchone()
                if record is None:
                    raise ValueError(f"missing catalogued leaf at {q}/{i}")
                blob, old = record
                if int(value) > 1 << int.from_bytes(blob, "little").bit_count():
                    raise ValueError(f"impossible exact count at {q}/{i}")
                if old is not None and old != value:
                    raise ValueError(f"conflicting exact counts at {q}/{i}")
                if old is None:
                    self.db.execute("UPDATE leaves SET answer=?,last_result='imported' WHERE q=? AND id=?", (value,q,i))
                    added += 1
            if added or not quiet:
                self.finalize(q)
        if added or not quiet:
            print(f"q={q} imported {added} new exact leaves from {path.name}", flush=True)
        return added

    def import_bundle(self, directory):
        if not directory.is_dir():
            raise ValueError(f"missing bundled leaf directory {directory}")
        files = sorted(directory.glob("*.json.gz"))
        added = sum(self.import_certificate(path, skip_exact=True, quiet=True) for path in files)
        # Pre-incremental databases used a directory-wide marker. Leaf answers
        # already committed by that version are sufficient for a safe replay.
        with self.db:
            self.db.execute("DELETE FROM metadata WHERE key='bundled_leaves_imported'")
        print(f"Checked {len(files)} bundled archives, imported {added} new exact leaves.", flush=True)

    def finalize(self, q):
        size, occurrences, offset, ref, old = self.db.execute(
            "SELECT leaf_count,occurrences,removed,reference,computed FROM roots WHERE q=?", (q,)).fetchone()
        if size is None or old is not None:
            return
        n, solved, total = self.db.execute(
            "SELECT count(*),count(answer),sum(mult) FROM leaves WHERE q=?", (q,)).fetchone()
        if (n,total) != (size,occurrences):
            raise ValueError(f"stored coverage mismatch at {q}")
        if n != solved:
            return
        h = sum(int(answer)*mult for answer,mult in self.db.execute("SELECT answer,mult FROM leaves WHERE q=?", (q,)))
        t = h-offset
        if t < 1 or (ref is not None and int(ref) != t):
            raise ValueError(f"root sum disagrees with reference at {q}")
        self.db.execute("UPDATE roots SET computed=? WHERE q=?", (str(t),q))


def solve_leaf(exe, scratch, coords, q, index, mask_bytes, seconds, stop):
    mask = int.from_bytes(mask_bytes, "little")
    path = scratch / f"leaf-{q}-{index}.txt"
    path.write_text(input_text(q, mask, coords), encoding="ascii")
    proc = None
    try:
        command = [str(exe),str(path),"100000","fill","hybrid","1400000","12",str(seconds)]
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                text=True, creationflags=CREATE_FLAGS)
        deadline = time.monotonic() + seconds + 20
        while True:
            if stop.is_set():
                return None, "interrupted"
            try:
                out, err = proc.communicate(timeout=0.4)
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() >= deadline:
                    return None, "external_timeout"
        if proc.returncode:
            raise RuntimeError(f"counter failed at {q}/{index}: {err.strip() or out.strip()}")
        if field(out, "q") != q or field(out, "vertices") != mask.bit_count():
            raise ValueError(f"counter returned wrong input identity at {q}/{index}")
        if re.search(r"\btimeout\b", out):
            return None, "timeout"
        if not re.search(r"\bcomplete\b", out):
            raise ValueError(f"counter returned unknown status at {q}/{index}")
        value = field(out,"a_H")
        if value != field(out,"a_T") or not 1 <= value <= 1 << mask.bit_count():
            raise ValueError(f"invalid exact leaf at {q}/{index}")
        return str(value), "complete"
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.communicate()
        path.unlink(missing_ok=True)


def run_root(campaign, q, args, remaining):
    db = campaign.db
    stop = threading.Event()
    scheduled = 0
    cursor = -1
    pending = {}
    last = time.monotonic()
    finished = timed_out = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        try:
            while True:
                room = args.workers - len(pending)
                if remaining is not None:
                    room = min(room, remaining-scheduled)
                if room:
                    rows = db.execute("SELECT id,mask FROM leaves WHERE q=? AND id>? AND answer IS NULL AND coalesce(last_result,'')!='refining' ORDER BY id LIMIT ?",
                                      (q,cursor,room)).fetchall()
                    for i, blob in rows:
                        f = pool.submit(solve_leaf, campaign.exe, campaign.scratch, campaign.coords,
                                        q, i, blob, args.seconds, stop)
                        pending[f] = i
                        cursor = i
                        scheduled += 1
                if not pending:
                    break
                completed, _ = wait(pending, timeout=1, return_when=FIRST_COMPLETED)
                for f in completed:
                    i = pending.pop(f)
                    answer, status = f.result()
                    with db:
                        db.execute("UPDATE leaves SET answer=?,last_result=?,attempts=attempts+1 WHERE q=? AND id=? AND answer IS NULL",
                                   (answer,status,q,i))
                    finished += int(answer is not None)
                    timed_out += int(answer is None)
                if time.monotonic()-last >= 30:
                    print(f"q={q} this pass exact={finished} timeout={timed_out} active={len(pending)}",flush=True)
                    last=time.monotonic()
        finally:
            stop.set()
    with db:
        campaign.finalize(q)
    print(f"q={q} this pass exact={finished} timeout={timed_out}",flush=True)
    return scheduled


def report(db, target, selected):
    rows = db.execute("SELECT q,n_h,removed,weight,reference,computed,leaf_count,occurrences FROM roots ORDER BY q").fetchall()
    counts = {q:int(computed if computed is not None else ref)
              for q,_,_,_,ref,computed,_,_ in rows if computed is not None or ref is not None}
    counts_sql = db.execute("SELECT count(*),count(answer) FROM leaves").fetchone()
    result = {"snapshot":818,"exact_roots":len(counts),"target_roots":len(rows),
              "catalogued_leaves":counts_sql[0],"exact_catalogued_leaves":counts_sql[1],
              "a_G3":None,"g4":None}
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='refinement'").fetchone():
        refinement_scope = "" if selected is None else " WHERE q=?"
        refinement_args = () if selected is None else (selected,)
        result["refinement_nodes"] = dict(db.execute(
            "SELECT state,count(*) FROM refinement" + refinement_scope + " GROUP BY state", refinement_args))
    antichain_path = EVIDENCE / "restart-20261130" / "antichain-total-formula.json"
    if antichain_path.exists():
        formula = read_json(antichain_path)
        terms = {r["q"]: int(r["coefficient"]) for r in formula["terms"]}
        if len(terms) != len(formula["terms"]) or terms.keys() != {r[0] for r in rows}:
            raise ValueError("antichain formula has incompatible coordinates")
        needed = {q for q, w in terms.items() if w}
        if needed <= counts.keys():
            result["a_G3"] = str(int(formula["constant_for_trimmed_counts"]) +
                                 sum(terms[q]*counts[q] for q in needed))
    if selected is not None:
        row = next(r for r in rows if r[0]==selected)
        exact = counts.get(selected)
        solved = db.execute("SELECT count(answer) FROM leaves WHERE q=?", (selected,)).fetchone()[0]
        result["root"] = {"q":selected,"distinct":row[6],"occurrences":row[7],"solved":solved,
                          "a_H":None if exact is None else str(exact+row[2]),
                          "a_T":None if exact is None else str(exact),
                          "verified_by_leaf_sum":row[5] is not None}
    if len(counts)==len(rows):
        a = int(target["constant_for_trimmed_counts"])+sum(int(w)*counts[q] for q,_,_,w,*_ in rows)
        b = int(target["constant_for_n"])+sum(int(w)*(counts[q]+off) for q,_,off,w,*_ in rows)
        if a!=b or a<=0:
            raise ValueError("signed full and trimmed formulas disagree")
        result["g4"]=str(a)
    return result


def emit_report(db, target, selected, destination):
    result = report(db, target, selected)
    text = json.dumps(result, indent=2)
    print(text, flush=True)
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text + "\n", encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("q",help="current q, or all")
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--solver",type=Path,help="compiled ideal_bag_dp executable")
    parser.add_argument("--workers",type=int,default=1)
    parser.add_argument("--seconds",type=int,default=180)
    parser.add_argument("--max-leaves",type=int,help="maximum leaf attempts in this invocation")
    parser.add_argument("--import-leaves",type=Path,action="append",default=[],help="certificate .json.gz or directory")
    parser.add_argument("--bundled-leaves",type=Path,help="merge new answers from bundled archives on each invocation, skipping roots with exact totals")
    parser.add_argument("--skip-exact-imports",action="store_true",help="skip already exact roots during explicit leaf import")
    parser.add_argument("--recompute-known",action="store_true",help="also verify reference roots by complete leaf sums")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--status",action="store_true")
    mode.add_argument("--prepare-only",action="store_true")
    parser.add_argument("--report",type=Path,help="write the final summary as JSON")
    args=parser.parse_args()
    if args.workers<1 or args.seconds<1 or (args.max_leaves is not None and args.max_leaves<0):
        parser.error("workers and seconds must be positive; the attempt limit must be nonnegative")
    if args.status and (args.import_leaves or args.bundled_leaves):
        parser.error("--status cannot import results")
    target, rows, refs, census=load_targets()
    selected=None if args.q=="all" else int(args.q)
    if selected is not None and selected not in rows:
        parser.error("unknown target q")
    if args.status:
        if not args.db.is_file():
            parser.error("no campaign database at --db")
        # WAL readers can inspect an active writer without claiming its coordinator lock.
        db = sqlite3.connect(args.db.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            db.execute("BEGIN")
            if db.execute("SELECT value FROM metadata WHERE key='scheme'").fetchone() != ("snapshot818-full-H-frontier270-ideal-bag-v1",):
                raise ValueError("unsupported campaign schema")
            emit_report(db, target, selected, args.report)
        finally:
            db.close()
        return
    if args.solver is None or not args.solver.is_file():
        parser.error("--solver must name the compiled C++ executable")
    args.db.parent.mkdir(parents=True,exist_ok=True)
    with coordinator_lock(args.db):
        db=connect(args.db,rows,refs)
        try:
            with tempfile.TemporaryDirectory(prefix="g4-exact-") as work:
                campaign=Campaign(db,rows,census,args.solver.resolve(),Path(work))
                if args.bundled_leaves is not None:
                    campaign.import_bundle(args.bundled_leaves)
                for path in args.import_leaves:
                    sources=sorted(path.glob("*.json.gz")) if path.is_dir() else [path]
                    if not sources:
                        raise ValueError(f"no .json.gz certificates in {path}")
                    for source in sources:
                        campaign.import_certificate(source, skip_exact=args.skip_exact_imports)
                remaining=args.max_leaves
                for q in ([selected] if selected is not None else list(rows)):
                    known,computed=db.execute("SELECT reference,computed FROM roots WHERE q=?",(q,)).fetchone()
                    if computed is not None or (known is not None and not args.recompute_known):
                        continue
                    if remaining==0 and not args.prepare_only:
                        break
                    campaign.prepare(q)
                    if args.prepare_only:
                        continue
                    used=run_root(campaign,q,args,remaining)
                    if remaining is not None:
                        remaining-=used
            emit_report(db, target, selected, args.report)
        finally:
            db.close()


if __name__=="__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except KeyboardInterrupt:
        print("Interrupted. Committed leaf answers are available on restart.",file=sys.stderr)
        raise SystemExit(130)
