"""Recover all 1,474 join masses and verify both totals from the original order."""
from decimal import Decimal
from fractions import Fraction
import gzip
import json

from compute.bounds.restart_model import INFO, INTERFACE, OUT as PREVIOUS, STORAGE, historical_rows
from compute.common import iter_bits, read_json, read_order
from compute.join_histogram.common import load_ideal_masks
from compute.restart_exact.collect_shards import OUT, put
from compute.restart_exact.solve_campaign import load_targets


def solve_integer_system(matrix, rhs):
    n = len(rhs)
    if len(matrix) != n or any(len(row) != n for row in matrix):
        raise ValueError("expected a square historical system")
    a = [[Fraction(v) for v in row + [b]] for row, b in zip(matrix, rhs)]
    for i in range(n):
        pivot = next((j for j in range(i, n) if a[j][i]), None)
        if pivot is None:
            raise ArithmeticError("singular historical system")
        a[pivot], a[i] = a[i], a[pivot]
        value = a[i][i]
        a[i] = [v/value for v in a[i]]
        for j in range(n):
            factor = a[j][i]
            if j != i and factor:
                a[j] = [v-factor*p for v, p in zip(a[j], a[i])]
    result = [row[-1] for row in a]
    if any(v.denominator != 1 for v in result):
        raise ArithmeticError("a join mass was not integral")
    return [int(v) for v in result]


def full_totals(*, write_output=True):
    target, targets, trimmed, census = load_targets()
    counts = trimmed.copy()
    for q in targets.keys() - trimmed.keys():
        archive = json.loads(gzip.decompress((OUT / "leaves" / f"q{q}.json.gz").read_bytes()))
        answers = list(map(int, archive["answers"]))
        mult = archive.get("multiplicities", [1]*len(answers))
        if (archive["q"] != q or archive["n_h"] != targets[q][2] or
                len(answers) != census[str(q)] or len(answers) != len(mult) or
                any(type(m) != int or m < 1 for m in mult)):
            raise ValueError(f"incorrect archive at {q}")
        counts[q] = sum(v*m for v, m in zip(answers, mult)) - len(targets[q][4])
    untrim = {q: counts[q] + len(row[4]) for q, row in targets.items()}
    g4 = int(target["constant_for_trimmed_counts"]) + sum(row[5]*counts[q] for q, row in targets.items())
    if g4 != int(target["constant_for_n"]) + sum(row[5]*untrim[q] for q, row in targets.items()):
        raise ArithmeticError("singleton shift disagrees with the untrimmed formula")
    formula = read_json(PREVIOUS / "antichain-total-formula.json")
    antichains = int(formula["constant_for_trimmed_counts"]) + sum(
        row["coefficient"]*counts[row["q"]] for row in formula["terms"])
    sections = read_json(INTERFACE / "section_bounds.json")["rows"]
    symmetry = read_json(INTERFACE / "structure.json")["symmetry"]
    neg, mate = symmetry["negation"], symmetry["companion"]
    down, _ = read_order(STORAGE / "inputs/g3_order.bin")
    frozen, unknown = {}, set()
    for q in sorted(range(len(down)), key=lambda q: down[q].bit_count()):
        exact = sections[q]["d"]["exact"]
        if exact is None:
            unknown.add(q)
        else:
            frozen[q] = int(exact)-1-sum(frozen[v] for v in iter_bits(down[q] ^ (1 << q)))
    cols = sorted({min(q, mate[q]) for q in unknown} - {min(q, mate[q]) for q in untrim})
    ids = {rep: i for i, rep in enumerate(cols)}
    known = {min(q, mate[q]): value for q, value in untrim.items()}

    def expression(mask, c):
        terms = {}
        for q in iter_bits(mask):
            rep = min(q, mate[q])
            if q in frozen:
                c += frozen[q]
            elif rep in known:
                c += known[rep]
            else:
                i = ids[rep]
                terms[i] = terms.get(i, 0)+1
        return c, terms

    equations, _ = historical_rows(target, load_ideal_masks(), down,
                                    read_json(INFO / "section_status.json")["rows"], expression)
    if (len(frozen), len(known), len(cols), len(equations)) != (994, 231, 82, 82):
        raise ValueError("unexpected affine basis")
    if any(row.lower != row.upper for row in equations):
        raise ValueError("non-equality in historical basis")
    matrix = [[row.terms.get(i, 0) for i in range(len(cols))] for row in equations]
    extra = solve_integer_system(matrix, [row.upper for row in equations])
    if any(sum(v*extra[i] for i, v in row.terms.items()) != row.upper for row in equations):
        raise ArithmeticError("historical equation check failed")
    known.update(zip(cols, extra))
    masses = [frozen[q] if q in frozen else known[min(q, mate[q])] for q in range(len(down))]
    if any(v < 1 or v != masses[mate[q]] for q, v in enumerate(masses)):
        raise ArithmeticError("positivity or companion identity failed")
    for bracket in read_json(PREVIOUS / "kernel-intervals.json")["rows"]:
        value = masses[bracket["q"]]
        lo, hi = bracket.get("lower_n"), bracket.get("upper_n")
        if lo is not None and value < int(lo) or hi is not None and value > int(hi):
            raise ArithmeticError(f"mass violates the earlier bounds at q={bracket['q']}")
    d = [1+sum(masses[p] for p in iter_bits(s)) for s in down]
    for q, entry in enumerate(sections):
        for side, v in (("d", d[q]), ("w", d[neg[q]])):
            bracket = entry[side]
            if not int(bracket["lower"]) <= v <= int(bracket["upper"]):
                raise ArithmeticError(f"section {q} {side} violates published bounds")
            if bracket["exact"] is not None and int(bracket["exact"]) != v:
                raise ArithmeticError(f"section {q} {side} violates published exact value")
    if antichains != 1+sum(masses) or antichains != max(d):
        raise ArithmeticError("sum of join masses disagrees with antichain formula")
    if g4 != antichains+sum(m*d[neg[q]] for q, m in enumerate(masses)):
        raise ArithmeticError("original birthday-four formula disagrees with compressed objective")
    old = read_json(PREVIOUS / "bounds-certificate.json")
    for v, prior in ((g4, old), (antichains, old["a_G3"])):
        if not int(prior["lower"]["endpoint"]) <= v <= int(prior["upper"]["endpoint"]):
            raise ArithmeticError("result outside previous certified interval")
    result = {"snapshot":818, "g4":str(g4), "a_G3":str(antichains),
              "scientific_rounded":{"g4":format(Decimal(g4), ".12E"),
                                    "a_G3":format(Decimal(antichains), ".12E")},
              "target_counts":[{"q":q, "a_trimmed":str(counts[q]), "n":str(untrim[q])}
                               for q in sorted(counts)],
              "join_masses":list(map(str, masses)), "D":list(map(str, d))}
    if write_output:
        put(OUT / "exact-results.json", json.dumps(result, indent=2).encode()+b"\n")
    print(json.dumps({k:result[k] for k in ("snapshot", "g4", "a_G3")}))
    return result


if __name__ == "__main__":
    full_totals()
