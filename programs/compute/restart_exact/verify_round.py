"""Replay all saved leaf sums and exact substitutions from the round-two evidence."""
import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from compute.common import ROOT, read_json

BASE = ROOT / "evidence/restart-20261130"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, default=BASE)
    args = parser.parse_args()
    base = args.evidence
    targets = {r[0]:r for r in read_json(ROOT/"evidence/restart-exact-target-20261130.json")["targets"]}
    census = read_json(base/"leaf-census.json")["root_id_to_distinct_leaves"]
    exact = {r["q"]:int(r["a_trimmed"]) for r in read_json(base/"crosschecked-kernels.json")["rows"]}
    intervals = {r["q"]:r for r in read_json(base/"leaf-envelopes.json")["rows"]}
    stats = Counter()
    seen = set()
    for path in sorted((base/"leaves").glob("*.json.gz")):
        with gzip.open(path,"rt") as f:
            doc = json.load(f)
        q = doc["q"]
        _, _, nh, nt, removed, _ = targets[q]
        values = doc["answers"]
        if (q in seen or doc["frontier"] != 270 or doc["n_h"] != nh or
                doc["removed"] != len(removed) or nt+len(removed) != nh or
                len(values) != int(census[str(q)])):
            raise ValueError(f"invalid archive dimensions at {q}")
        seen.add(q)
        ms = doc.get("multiplicities", [1]*len(values))
        if len(ms)!=len(values) or any(type(m) is not int or m<1 for m in ms):
            raise ValueError(f"invalid multiplicities at {q}")
        done = sum(x is not None for x in values)
        total = sum(int(v)*m for v,m in zip(values,ms) if v is not None)
        if any(v is not None and (not isinstance(v,str) or not v.isdecimal() or int(v)<1) for v in values):
            raise ValueError(f"invalid count at {q}")
        stats["known_leaves"]+=done
        if done==len(values):
            if exact[q]+len(removed)!=total:
                raise ValueError(f"trimmed total disagrees at {q}")
            stats["full_archives"]+=1
        else:
            env = intervals[q]
            lower = total+sum(m for v,m in zip(values,ms) if v is None)
            methods = env["methods"]
            partial = next(x for x in methods if x["name"]=="exact-known-plus-one")
            if (q in exact or env["known"]!=done or env["leaves"]!=len(values) or
                    int(partial["lower_n"])!=lower or
                    max(int(x["lower_n"]) for x in methods)!=int(env["lower_n"]) or
                    min(int(x["upper_n"]) for x in methods if "upper_n" in x)!=int(env["upper_n"]) or
                    int(env["lower_n"])>int(env["upper_n"])):
                raise ValueError(f"partial archive disagrees at {q}")
            for m in methods:
                if "raw_lower" in m and (int(m["raw_lower"])>int(m["lower_n"]) or
                                          int(m["raw_upper"])<int(m["upper_n"])):
                    raise ValueError(f"exact substitutions weaken an endpoint at {q}")
            stats["partial_archives"]+=1
    if seen|exact.keys()!=targets.keys() or seen-exact.keys()!=intervals.keys():
        raise ValueError("target, exact and partial tables do not cover the same campaign")
    print(json.dumps({"status":"PASS_LEAF_SUMS","exact_roots":len(exact),**stats}))

if __name__=="__main__":
    main()
