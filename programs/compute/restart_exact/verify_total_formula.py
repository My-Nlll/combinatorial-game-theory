"""Check uniqueness and the integer formula for a(G3) on the 231 trimmed kernels."""
from collections import Counter

from compute.bounds.restart_model import OUT, TARGET, historical_rows
from compute.common import INFO, INTERFACE, N, STORAGE, iter_bits, read_json, read_order
from compute.join_histogram.common import load_ideal_masks


def bareiss_determinant(matrix):
    """Exact integer determinant with pivoting and fraction-free elimination."""
    work = [row.copy() for row in matrix]
    sign, last = 1, 1
    for i in range(len(work) - 1):
        if not work[i][i]:
            swap = next((j for j in range(i + 1, len(work)) if work[j][i]), None)
            if swap is None:
                return 0
            work[i], work[swap] = work[swap], work[i]
            sign = -sign
        pivot = work[i][i]
        for j in range(i + 1, len(work)):
            for k in range(i + 1, len(work)):
                value = work[j][k]*pivot - work[j][i]*work[i][k]
                quotient, remainder = divmod(value, last)
                if remainder:
                    raise ArithmeticError("inexact Bareiss division")
                work[j][k] = quotient
            work[j][i] = 0
        last = pivot
    return sign*work[-1][-1]


def verify():
    target = read_json(TARGET)
    formula = read_json(OUT / "antichain-total-formula.json")
    sections = read_json(INTERFACE / "section_bounds.json")
    if formula["snapshot"] != target["snapshot"] or formula["snapshot"] != sections["revision"]:
        raise ValueError("inconsistent snapshots")
    down, _ = read_order(STORAGE / "inputs/g3_order.bin")
    companion = read_json(INTERFACE / "structure.json")["symmetry"]["companion"]
    masses, orbits = {}, {}
    for q in sorted(range(N), key=lambda v:down[v].bit_count()):
        value = sections["rows"][q]["d"]["exact"]
        if value is None:
            orbits.setdefault(min(q, companion[q]), []).append(q)
        else:
            masses[q] = int(value)-1-sum(masses[j] for j in iter_bits(down[q] ^ (1<<q)))
    reps = sorted(orbits)
    orbit = {q:i for i,r in enumerate(reps) for q in orbits[r]}

    def expression(mask, constant):
        terms = Counter()
        for q in iter_bits(mask):
            if q in masses:
                constant += masses[q]
            else:
                terms[orbit[q]] += 1
        return constant, dict(terms)

    status = read_json(INFO / "section_status.json")["rows"]
    equations, _ = historical_rows(target, load_ideal_masks(), down, status, expression)
    trimmed = {row[0]:len(row[4]) for row in target["targets"]}
    columns = {orbit[q] for q in trimmed}
    missing = [i for i in range(len(reps)) if i not in columns]
    proof = formula["proof"]
    if (len(masses), len(reps), len(columns), len(missing), len(equations)) != (994,313,231,82,82):
        raise ValueError("unexpected basis dimensions")
    det = bareiss_determinant([[r.terms.get(i,0) for i in missing] for r in equations])
    if abs(det) != 1 or det != proof["integer_determinant"] or proof["degrees_of_freedom_after_all_targets"] != 0:
        raise ValueError("the historical equations do not give the stated integral basis")

    # Check the stored formula directly as an integer combination of equations.
    constant = 1 + sum(masses.values())
    coeff = [len(orbits[r]) for r in reps]
    multipliers = proof["historical_multipliers"]
    if len(multipliers) != len(equations) or any(type(v) != int for v in multipliers):
        raise ValueError("invalid multiplier vector")
    for multiplier, row in zip(multipliers, equations):
        if row.lower != row.upper:
            raise ValueError("expected an affine equality")
        constant += multiplier*row.upper
        for i, value in row.terms.items():
            coeff[i] -= multiplier*value
    if any(coeff[i] for i in missing) or constant != int(proof["untrimmed_constant"]):
        raise ValueError("failed elimination of the unmeasured columns")
    terms = formula["terms"]
    if len(terms) != len(trimmed) or {t["q"] for t in terms} != set(trimmed):
        raise ValueError("target coverage mismatch")
    for t in terms:
        q = t["q"]
        if t["coefficient"] != coeff[orbit[q]]:
            raise ValueError(f"wrong coefficient for q={q}")
        constant += trimmed[q]*coeff[orbit[q]]
    if constant != int(formula["constant_for_trimmed_counts"]):
        raise ValueError("incorrect constant after singleton trimming")
    print(f"PASS 313 orbit variables, 82 basis equations, complementary determinant {det}, 0 free variables, "
          f"{sum(v != 0 for v in coeff)} nonzero coefficients for a(G3).")


if __name__ == "__main__":
    verify()
