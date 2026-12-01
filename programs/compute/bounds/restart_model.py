"""Expand the 82 affine equations from the trace and section records."""
import csv
import json
from collections import Counter
from dataclasses import dataclass
from functools import reduce
from operator import or_
from zipfile import ZipFile
from compute.common import ROOT, N, INFO, INTERFACE, STORAGE, iter_bits

TARGET = ROOT / "evidence/restart-exact-target-20261130.json"
OUT = ROOT / "evidence/restart-20261130"


@dataclass
class Row:
    name: str
    terms: dict
    lower: int
    upper: int


def combine(left, right):
    a, x = left
    b, y = right
    result = Counter(x)
    result.subtract(y)
    return a - b, {i: v for i, v in result.items() if v}


def historical_rows(target, masks, down, status, expr):
    """Replay the frozen affine sources using both historical and current numbering."""
    names = target["inputs"]["legacy_files"]
    with ZipFile(ROOT / target["inputs"]["portable_legacy_inputs"]) as archive:
        games, core_records, classes, counts = [
            archive.read(names[i]).decode("utf-8-sig").splitlines() for i in range(4)
        ]
    perm = target["coordinates"]["legacy_Q44_bit_to_current_bit"]
    loc = {m: q for q, m in enumerate(masks)}
    ordinal, old_games = [], []
    for line in games:
        fields = line.split()
        if fields[0] == "G":
            assert int(fields[1]) == len(ordinal)
            ordinal.append(loc[sum(1 << perm[i] for i in iter_bits(int(fields[2], 16)))])
        elif fields[0] == "O":
            old_games.append(int(fields[2]))
    assert len(set(ordinal)) == N and len(old_games) == 22
    older = sum(1 << ordinal[k] for k in old_games)
    trace = [s & older for s in down]
    cores = {int(row["core_id"]): int(row["iso_or_anti_class"])
             for row in csv.DictReader(classes, delimiter="\t")}
    by_mask = {}
    for line in core_records:
        row = json.loads(line)
        m = sum(1 << ordinal[j] for j in iter_bits(int(row["state_hex"], 16)))
        by_mask[m] = cores[row["core_id"]]
    f_class, first, f_value, d_class = [], {}, {}, {}
    for t, q in enumerate(ordinal):
        s = down[q] & ~reduce(or_, (down[e] for e in iter_bits(trace[q])), 0)
        c = by_mask[s]
        f_class.append(c)
        first.setdefault(c, t)
        d_class.setdefault(status[q]["d"]["class_id"], q)
        same = sum(1 << j for j in iter_bits(down[q]) if trace[j] == trace[q])
        f_value[t] = expr(same, int(not trace[q]))
    known = {int(r["class"]): int(r["ideal_count"]) for r in csv.DictReader(counts, delimiter="\t")}
    known.update({int(k): int(v) for k,v in target["inputs"]["supplement_to_legacy_Q07_exact_F_counts"].items()})

    def expression(kind, identifier):
        if kind == "f":
            return f_value[first[identifier]]
        q = d_class[identifier]
        if kind == "n":
            return expr(1 << q, 0)
        if kind == "d":
            return expr(down[q], 1)
        raise ValueError(kind)

    rows = []
    for i, (mode, *data) in enumerate(target["basis_sources"]):
        if mode == "archived_f":
            t, c = data
            assert f_class[t] == c
            lhs, rhs = f_value[t], (known[c], {})
        elif mode == "same_f":
            t, t0, c = data
            assert f_class[t] == f_class[t0] == c
            lhs, rhs = f_value[t], f_value[t0]
        else:
            assert mode == "trimmed_isomorphism"
            ka, a, da, kb, b, db = data
            ca, va = expression(ka, a)
            cb, vb = expression(kb, b)
            lhs, rhs = (ca-da, va), (cb-db, vb)
        c, v = combine(lhs, rhs)
        rows.append(Row(f"historical:{i}", v, -c, -c))
    archived = {mask:known[c] for mask,c in by_mask.items() if c in known}
    return rows, archived
