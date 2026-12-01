"""Import immutable result pages, replay their coverage, and merge the disjoint shards."""
import argparse
import base64
import gzip
import json
from pathlib import Path

from compute.common import ROOT
from compute.restart_exact.solve_campaign import load_targets


OUT = ROOT / "evidence/full-s818"
SEEDS = ROOT / "evidence/restart-20261130/leaves"


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    stage = path.with_suffix(path.suffix + ".tmp")
    stage.write_bytes(data)
    stage.replace(path)


def import_page(shard, page, data):
    if type(shard) is not int or type(page) is not int or shard not in (0, 1) or page < 0:
        raise ValueError("invalid page coordinates")
    records = json.loads(gzip.decompress(data))
    if not 1 <= len(records) <= 768:
        raise ValueError("invalid page size")
    for q, i, answer in records:
        if type(q) is not int or type(i) is not int or i < 0 or i % 2 != shard:
            raise ValueError("invalid leaf coordinates")
        if not isinstance(answer, str) or str(int(answer)) != answer or not 1 <= int(answer) <= 1 << 270:
            raise ValueError("invalid leaf count")
    dest = OUT / "checkpoints" / str(shard) / f"{page:05}.json.gz"
    if dest.exists() and dest.read_bytes() != data:
        raise ValueError(f"conflicting page {dest}")
    put(dest, data)


def read_pages(packet):
    for item in json.loads(packet.read_text(encoding="utf-8")):
        import_page(item["shard"], item["page"], base64.b64decode(item["base64"], validate=True))
    packet.unlink()


def coverage(shards, finished):
    _, targets, refs, census = load_targets()
    roots = {q: json.loads(gzip.decompress((SEEDS / f"q{q}.json.gz").read_bytes()))
             for q in targets if q not in refs}
    if len(roots) != 62 or any(len(r["answers"]) != census[str(q)] for q, r in roots.items()):
        raise ValueError("wrong seed catalogue")
    initial = sum(sum(a is not None for a in r["answers"]) for r in roots.values())
    if initial != 1517:
        raise ValueError("wrong number of pre-existing answers")
    counts = {}
    for shard in shards:
        pages = sorted((OUT / "checkpoints" / str(shard)).glob("*.json.gz"))
        actual = 0
        for j, path in enumerate(pages):
            rows = json.loads(gzip.decompress(path.read_bytes()))
            if path.name != f"{j:05}.json.gz" or len(rows) != 768 and j+1 != len(pages):
                raise ValueError(f"missing or incomplete checkpoint page {path}")
            for q, i, value in rows:
                answers = roots[q]["answers"]
                if not 0 <= i < len(answers) or i % 2 != shard or answers[i] is not None:
                    raise ValueError(f"duplicate or out-of-partition leaf {q},{i}")
                if type(value) is not str or str(int(value)) != value or not 1 <= int(value) <= 1 << 270:
                    raise ValueError(f"invalid count at {q},{i}")
                answers[i] = value
                actual += 1
        pending = sum(r["answers"][shard::2].count(None) for r in roots.values())
        counts[shard] = dict(pages=len(pages), received=actual, missing=pending)
        if finished and pending:
            raise ValueError(f"shard {shard} missing {pending} records")
    return roots, counts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("import").add_argument("packet", type=Path)
    check = sub.add_parser("check")
    check.add_argument("--shard", type=int, choices=(0, 1))
    check.add_argument("--complete", action="store_true")
    sub.add_parser("merge")
    args = p.parse_args()
    if args.cmd == "import":
        read_pages(args.packet)
        return
    shards = [args.shard] if getattr(args, "shard", None) is not None else range(2)
    roots, counts = coverage(shards, args.cmd == "merge" or args.complete)
    print(json.dumps(counts))
    if args.cmd == "merge":
        for q, archive in roots.items():
            data = json.dumps(archive, separators=(",", ":")).encode()
            put(OUT / "leaves" / f"q{q}.json.gz", gzip.compress(data, mtime=0))


if __name__ == "__main__":
    main()
