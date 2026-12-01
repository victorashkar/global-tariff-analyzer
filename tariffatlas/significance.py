"""Is an average abnormal return more than luck?

student_p     two-sided p-value of a t statistic; assumes event averages are near normal
sign_test     counts events above zero; assumes nothing but independence, and is weak
signed_rank   Wilcoxon: ranks the sizes as well; assumes a symmetric spread around the middle
holm, bh      adjust p-values when many industries are tested at once. Holm bounds the
              chance of any false alarm; Benjamini-Hochberg bounds the expected share of
              false ones among those called significant, so it is the less strict.
"""
import math


def student_p(t, freedom):
    """Two-sided: the regularized incomplete beta function at freedom / (freedom + t squared)."""
    return incomplete_beta(freedom / 2, 0.5, freedom / (freedom + t * t))


def incomplete_beta(a, b, x):
    if x <= 0 or x >= 1:
        return float(x >= 1)
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                     + a * math.log(x) + b * math.log1p(-x))
    # The continued fraction converges fast on one side; use symmetry on the other.
    if x < (a + 1) / (a + b + 2):
        return front * _beta_fraction(a, b, x) / a
    return 1 - front * _beta_fraction(b, a, 1 - x) / b


def _beta_fraction(a, b, x, tolerance=1e-14):
    """Continued fraction of the incomplete beta function, evaluated by Lentz's method."""
    tiny = 1e-300
    c, d = 1.0, 1 / (1 - (a + b) * x / (a + 1) or tiny)
    result = d
    for m in range(1, 1000):
        for numerator in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)),
                          -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
            d = 1 / (1 + numerator * d or tiny)
            c = 1 + numerator / c or tiny
            result *= c * d
        if abs(c * d - 1) < tolerance:
            return result
    raise ArithmeticError("the incomplete beta function did not converge")


def sign_test(values):
    """Two-sided binomial p-value; zeros carry no sign and are dropped."""
    signs = [v > 0 for v in values if v != 0]
    n = len(signs)
    if not n:
        return 1.0
    smaller = min(sum(signs), n - sum(signs))
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(smaller + 1)) / 2 ** n)


def ranks(values):
    """Ranks from 1 of the sizes; ties share the average of their ranks."""
    order = sorted(range(len(values)), key=lambda i: abs(values[i]))
    out, start = [0.0] * len(values), 0
    while start < len(order):
        stop = start
        while stop + 1 < len(order) and abs(values[order[stop + 1]]) == abs(values[order[start]]):
            stop += 1
        for position in range(start, stop + 1):
            out[order[position]] = (start + stop) / 2 + 1
        start = stop + 1
    return out


def signed_rank(values):
    """Exact two-sided Wilcoxon signed-rank p-value; zeros are dropped."""
    values = [v for v in values if v != 0]
    if not values:
        return 1.0
    doubled = [round(2 * r) for r in ranks(values)]            # ties give halves; doubling keeps integers
    total = sum(doubled)
    ways = [1] + [0] * total                                   # ways[s]: sign patterns with rank sum s
    for rank in doubled:
        for s in range(total, rank - 1, -1):
            ways[s] += ways[s - rank]
    positive = sum(r for r, v in zip(doubled, values) if v > 0)
    smaller = min(positive, total - positive)
    return min(1.0, 2 * sum(ways[:smaller + 1]) / 2 ** len(values))


def holm(p_values):
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    out, running = [0.0] * len(p_values), 0.0
    for place, i in enumerate(order):
        running = max(running, min(1.0, (len(p_values) - place) * p_values[i]))
        out[i] = running
    return out


def bh(p_values):
    order = sorted(range(len(p_values)), key=lambda i: p_values[i])
    out, running = [0.0] * len(p_values), 1.0
    for place in range(len(order), 0, -1):
        i = order[place - 1]
        running = min(running, p_values[i] * len(p_values) / place)
        out[i] = running
    return out
