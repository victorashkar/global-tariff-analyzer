import random

import pytest

from tariffatlas import significance as sig


@pytest.mark.parametrize("t,freedom,p", [
    (12.706, 1, 0.05), (2.201, 11, 0.05), (2.120, 16, 0.05), (2.921, 16, 0.01), (1.960, 100000, 0.05)])
def test_student_p_matches_printed_tables(t, freedom, p):
    assert sig.student_p(t, freedom) == pytest.approx(p, abs=2e-4)


def test_student_p_with_one_degree_of_freedom_is_the_cauchy_result():
    """t = 1 cuts the Cauchy distribution at the quartile, so p is exactly one half."""
    assert sig.student_p(1, 1) == pytest.approx(0.5)
    assert sig.student_p(0, 7) == 1 and sig.student_p(-2.5, 9) == sig.student_p(2.5, 9)


def test_incomplete_beta_has_closed_forms():
    assert sig.incomplete_beta(1, 1, 0.3) == pytest.approx(0.3)
    assert sig.incomplete_beta(2, 1, 0.3) == pytest.approx(0.09)
    assert sig.incomplete_beta(2.5, 4, 0.3) == pytest.approx(1 - sig.incomplete_beta(4, 2.5, 0.7))


def test_sign_test_by_hand():
    """One of six above zero: 2 x (1 + 6) / 64."""
    assert sig.sign_test([1, -1, -2, -3, -4, -5]) == pytest.approx(14 / 64)
    assert sig.sign_test([1, -1]) == 1 and sig.sign_test([0, 0]) == 1


def test_ranks_share_ties():
    assert sig.ranks([3, -1, 1, 10]) == [3, 1.5, 1.5, 4]


def test_signed_rank_by_hand():
    """Of 32 sign patterns, one per side is as extreme as all five negative, and two per side
    (rank sums 0 and 1) are as extreme as only the smallest being positive."""
    assert sig.signed_rank([-1, -2, -3, -4, -5]) == pytest.approx(2 / 32)
    assert sig.signed_rank([1, -2, -3, -4, -5]) == pytest.approx(4 / 32)


def test_signed_rank_critical_value_from_the_printed_table():
    """n = 10: a rank sum of 8 is significant at 5% two-sided and 9 is not."""
    def with_sum(*positive):
        return sig.signed_rank([k if k in positive else -k for k in range(1, 11)])
    assert with_sum(8) < 0.05 < with_sum(9)


def test_signed_rank_is_uniform_when_there_is_no_effect():
    rng = random.Random(5)
    p = [sig.signed_rank([rng.gauss(0, 1) for _ in range(15)]) for _ in range(2000)]
    assert sum(x <= 0.05 for x in p) / 2000 == pytest.approx(0.05, abs=0.012)


def test_holm_by_hand():
    """Sorted 0.01, 0.02, 0.04 times 3, 2, 1 = 0.03, 0.04, 0.04."""
    assert sig.holm([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.04])


def test_benjamini_hochberg_by_hand():
    """Sorted 0.01, 0.02, 0.04 times 3/1, 3/2, 3/3 = 0.03, 0.03, 0.04."""
    assert sig.bh([0.04, 0.01, 0.02]) == pytest.approx([0.04, 0.03, 0.03])


def test_adjusted_values_are_ordered_raw_bh_holm():
    rng = random.Random(1)
    raw = [rng.random() for _ in range(24)]
    for p, q, h in zip(raw, sig.bh(raw), sig.holm(raw)):
        assert p <= q <= h <= 1
