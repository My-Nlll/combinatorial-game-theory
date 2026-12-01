"""Replay the archived computation and compare it with the entire published data table."""
import gzip
import json

from compute.common import INTERFACE, STORAGE, read_json, read_order
from compute.join_histogram.common import load_ideal_masks
from compute.restart_exact.export_ideal_bag_input import full_kernel, load_geometry
from compute.restart_exact import verify_round,verify_total_formula
from compute.restart_exact.collect_shards import OUT,coverage
from compute.restart_exact.full_totals import full_totals
from compute.restart_exact.order_witnesses import audit
from compute.restart_exact.solve_campaign import EVIDENCE


def check_pointwise(table):
    """Independent inclusion-exclusion on the maximal bits of each ideal."""
    coords = load_ideal_masks()
    sections = dict(zip(coords, map(int, table["D"]), strict=True))
    for q, x in enumerate(coords):
        removable = [1 << b for b in range(x.bit_length())
                     if x & (1 << b) and x ^ (1 << b) in sections]
        exposed = sum(removable)
        removed = exposed
        total = 0
        while True:
            term = sections[x ^ removed]
            total += -term if removed.bit_count() % 2 else term
            if not removed:
                break
            removed = (removed - 1) & exposed
        if total - int(x == 0) != int(table["join_masses"][q]):
            raise ArithmeticError(f"inclusion-exclusion differs at vertex {q}")


def check_catalogue_receipt(published):
    down, up, _, generators = load_geometry()
    target = read_json(EVIDENCE / "restart-exact-target-20261130.json")
    for q, _, size, trimmed_size, removed, _ in target["targets"]:
        kernel = full_kernel(q, down, generators)
        singles = [i for i in range(len(down)) if kernel >> i & 1 and not kernel & ~(down[i] | up[i])]
        if size != kernel.bit_count() or sorted(removed) != singles or trimmed_size != size - len(singles):
            raise ValueError(f"target geometry differs at vertex {q}")
    audit_rows = read_json(OUT / "catalogue-audit.json")["rows"]
    sources = {int(p.name[1:-8]): p for p in (EVIDENCE / "restart-20261130/leaves").glob("q*.json.gz")}
    sources.update({int(p.name[1:-8]): p for p in (OUT / "leaves").glob("q*.json.gz")})
    if len(audit_rows) != 177 or {r["q"] for r in audit_rows} != set(sources):
        raise ValueError("final root audit is incomplete")
    total_leaves = 0
    for r in audit_rows:
        archive = json.loads(gzip.decompress(sources[r["q"]].read_bytes()))
        answers = archive["answers"]
        weights = archive.get("multiplicities", [1] * len(answers))
        if (r["leaves"] != len(answers) or r["occurrences"] != sum(weights)
                or sum(int(a)*m for a,m in zip(answers, weights)) != int(published["join_masses"][r["q"]])):
            raise ArithmeticError("catalogue total disagrees")
        checked = [(i, n, a) for i, n, a in r["checks"] if a is not None]
        if len(checked) != 1 or any(n <= 0 or answers[i] != a for i, n, a in checked):
            raise ValueError("missing or inconsistent fresh frontier check")
        total_leaves += len(answers)
    if total_leaves != 446995:
        raise ValueError("incomplete outer catalogue")
    print("PASS 231 root geometries, retained audit of 446995 positions and 177 leaf recounts.")


def main():
    if not __debug__:
        raise RuntimeError("run the verifier without Python's optimization flag")
    published=read_json(OUT/"exact-results.json")
    constants = audit()
    trace = read_json(OUT / "trace-recount.json")
    expected_trace = sorted([key, mask.bit_count(), str(value)] for key, (mask, value) in constants.items())
    if sorted(trace["rows"]) != expected_trace:
        raise ValueError("trace recount disagrees with numerical basis rows")
    structure = read_json(INTERFACE / "structure.json")
    partition = structure["partition"]
    block_counts = [
        [key, partition["blocks"].count(key), str(value)]
        for key, value in enumerate(partition["exact_antichain_counts"])
    ]
    if read_json(OUT / "block-recount.json")["rows"] != block_counts:
        raise ValueError("block recount disagrees with partition")
    product = int(block_counts[0][2]) * int(block_counts[1][2])
    if product >= 2**123:
        raise ValueError("arithmetic bound exceeded")
    verify_total_formula.verify()
    verify_round.main()
    roots,parts=coverage(range(2),True)
    for q,root in roots.items():
        if root!=json.loads(gzip.decompress((OUT/"leaves"/f"q{q}.json.gz").read_bytes())):
            raise ValueError(f"merged root {q} differs from its incoming pages")
    if full_totals(write_output=False) != published:
        raise ValueError("reconstructed tables differ from the published tables")
    check_pointwise(published)
    check_catalogue_receipt(published)
    samples = read_json(OUT / "independent-leaf-sample.json")
    checks = {(r["q"], r["id"]): r["answer"] for r in samples if "answer" in r}
    if any(roots[q]["answers"][i] != answer for (q, i), answer in checks.items()):
        raise ValueError("archived frontier sample differs from leaf records")
    checked, sampled = len(checks), len({q for q, _ in checks})
    if (checked,sampled)!=(120,62):
        raise ValueError("sample census mismatch")
    receipt=read_json(OUT/"verified.json")
    if any(receipt[k]!=published[k] for k in ("g4","a_G3")):
        raise ValueError("completion record disagrees with the paper")
    anchors=read_json(OUT/"anchor-recount.json")
    base=read_json(INTERFACE/"section_bounds.json")["rows"]
    refs=read_json(EVIDENCE/"restart-20261130/crosschecked-kernels.json")["rows"]
    ids={q for q,r in enumerate(base) if r["d"]["exact"] is not None}
    unknown = ((1 << len(base)) - 1) ^ sum(1 << q for q in ids)
    down, _ = read_order(STORAGE / "inputs/g3_order.bin")
    neg = structure["symmetry"]["negation"]
    if any(down[neg[q]] & unknown for q in range(len(base)) if q not in ids):
        raise ValueError("day-four objective has an unknown quadratic term")
    ids.update(r["q"] for r in refs if r["provenance"]!="complete_chain_prefix_leaf_partition")
    rows=anchors["rows"]
    if len(rows)!=len(ids) or {q for q,_,_ in rows}!=ids or any(
            published["join_masses"][q]!=answer for q,_,answer in rows):
        raise ValueError("checked anchor recount disagrees")
    print(f"PASS {len(rows)} anchor entries, {sum(v['received'] for v in parts.values())} new leaves, "
          f"{checked} independent samples over {sampled} roots, both integers and all pointwise tables.")


if __name__=="__main__":
    main()
