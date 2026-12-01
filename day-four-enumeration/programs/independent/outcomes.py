"""Count outcomes and negation-fixed values, and bound the width of day four.

Run python -B programs/independent/outcomes.py from any directory.
The small-day checks compare the formulas with Conway comparison of game forms.
"""
import gzip
import json
from pathlib import Path

from order import Order, bits, external_forms, le, negate, next_small_day


def statistics(masses, down, opposite, zero):
    principal = [1 + sum(masses[x] for x in bits(scope)) for scope in down]
    total = 1 + sum(masses) + sum(
        mass * principal[opposite[q]] for q, mass in enumerate(masses))
    nonnegative = sum(mass * principal[opposite[q]] for q, mass in enumerate(masses)
                      if down[q] & (1 << zero))
    fixed = 1 + sum(mass for q, mass in enumerate(masses) if down[opposite[q]] & (1 << q))
    return principal, dict(total=total, positive=nonnegative-1, negative=nonnegative-1,
                           zero=1, fuzzy=total-2*nonnegative+1, self_negative=fixed)


def small_day_masses(forms, down):
    # Choose each nonempty antichain once. Its join is the least common upper bound.
    n = len(forms)
    up = [sum(1 << y for y in range(n) if down[y] & (1 << x)) for x in range(n)]
    masses = [0] * n

    def visit(available, upper_bounds):
        while available:
            bit = available & -available
            available ^= bit
            q = bit.bit_length() - 1
            new_upper = upper_bounds & up[q]
            join = min(bits(new_upper), key=lambda x: down[x].bit_count())
            masses[join] += 1
            visit(available & ~(down[q] | up[q]), new_upper)

    visit((1 << n)-1, (1 << n)-1)
    return masses


def check_small_days():
    zero = (), ()
    first = next_small_day([zero])
    second = next_small_day(first)
    days = [[zero], first, second, external_forms()]
    checked = []
    for forms, following in zip(days, days[1:]):
        down = [sum(1 << i for i, x in enumerate(forms) if le(x, y)) for y in forms]
        opposite = [next(i for i, x in enumerate(forms) if le(x, negate(y)) and le(negate(y), x))
                    for y in forms]
        _, predicted = statistics(small_day_masses(forms, down), down, opposite, forms.index(zero))
        direct = dict(total=len(following), positive=0, negative=0, zero=0, fuzzy=0, self_negative=0)
        for x in following:
            nonnegative, nonpositive = le(zero, x), le(x, zero)
            label = {(True, True): "zero", (True, False): "positive",
                     (False, True): "negative", (False, False): "fuzzy"}[nonnegative, nonpositive]
            direct[label] += 1
            direct["self_negative"] += le(x, negate(x)) and le(negate(x), x)
        if predicted != direct:
            raise ArithmeticError((predicted, direct))
        checked.append(direct)
    return checked


def width_bound(order, masses, total):
    # With lower antichain B of join q, the size of its ideal lies in
    # [minimum[q], maximum[q]]. Apply the same bounds to the negated upper antichain.
    minimum = [max(1, forced.bit_count()) for forced in order.forced]
    maximum = [scope.bit_count() for scope in order.down]
    band = [0] * (order.n+1)
    band[0] = 1  # both antichains empty
    for q, mass in enumerate(masses):
        band[maximum[q]] += 2*mass  # exactly one empty
        for s in bits(order.down[order.neg[q]]):
            radius = max(maximum[q]-minimum[s], maximum[s]-minimum[q])
            band[radius] += mass*masses[s]
    if sum(band) != total:
        raise ArithmeticError("band multiplicities do not cover all games")
    covered = best = 0
    for h, count in enumerate(band):
        covered += count
        width = (covered+2*h) // (2*h+1)
        if width > best:
            best = width
            result = dict(radius=h, guaranteed_games=covered, width_at_least=width)
    return result


def main():
    small = check_small_days()
    order = Order()
    path = Path(__file__).resolve().parents[2] / "evidence/independent/run/results.json.gz"
    with gzip.open(path, "rt", encoding="utf8") as f:
        data = json.load(f)
    zero = order.published_ids[external_forms().index(((), ()))]
    if order.coords != data["coordinates"] or zero != order.generators[0]:
        raise ValueError("coordinate labels or zero generator disagree")
    masses = list(map(int, data["join_masses"]))
    principal, day_four = statistics(masses, order.down, order.neg, zero)
    if (principal != list(map(int, data["D"])) or day_four["total"] != int(data["g4"])
            or 1 + sum(masses) != int(data["a_G3"])):
        raise ArithmeticError("archived totals disagree")
    print(json.dumps(dict(checked_days_one_to_three=small, day_four=day_four,
                          day_four_width=width_bound(order, masses, day_four["total"])), indent=2))


if __name__ == "__main__":
    main()
